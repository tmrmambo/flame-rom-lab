#!/usr/bin/env bash
# Extract the Xiaomi thermal daemon and its libs and look at how the encrypted thermal-*.conf are decrypted.
# Read-only analysis of the vendor image.  usage: thermal_job.sh <firmware_url>
set -uo pipefail
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
bash "$HERE/ci/prep_mount.sh" "$1" || exit 1
OUT="$HERE/thermal_out"; mkdir -p "$OUT/bin" "$OUT/conf"; LOG="$OUT/log.txt"; : > "$LOG"
say() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }
V=/mnt/lab/vendor
for f in bin/mi_thermald bin/MI_IC bin/MI_RIC bin/thermal-engine-v2 bin/hw/android.hardware.thermal-service.qti lib64/libthermalclient.so lib64/libcrypto.so lib64/libssl.so lib64/libcrypto_data.so; do
  [ -f "$V/$f" ] && { sudo cp "$V/$f" "$OUT/bin/$(echo $f | tr / _)"; say "copied $f $(stat -c %s "$V/$f")"; } || say "MISSING $f"
done
sudo cp "$V"/etc/thermal*.conf "$V"/etc/thermald-devices.conf "$OUT/conf/" 2>/dev/null
sudo cp "$V"/etc/init/init.mi_thermald.rc "$OUT/conf/" 2>/dev/null
sudo chown -R "$(id -u):$(id -g)" "$OUT"
cd "$OUT/bin"
M=vendor_mi_thermald
say "== readelf"
readelf -h -d "$M" > "$OUT/mi_thermald.readelf.txt" 2>&1
readelf --dyn-syms -W "$M" 2>/dev/null | awk '{print $5, $7, $8}' | sort -u > "$OUT/mi_thermald.dynsyms.txt"
grep -iE 'EVP_|AES|DES_|MD5|SHA|HMAC|PKCS|BIO_|RSA|decrypt|cipher|RAND|PBKDF|CRYPTO' "$OUT/mi_thermald.dynsyms.txt" > "$OUT/mi_thermald.crypto_imports.txt" 2>&1
wc -l "$OUT/mi_thermald.crypto_imports.txt" | tee -a "$LOG"
say "== strings"
strings -a -n 4 "$M" > "$OUT/mi_thermald.strings.txt"
strings -a -n 4 -t x "$M" > "$OUT/mi_thermald.strings_off.txt"
grep -inE 'thermal-|\.conf|/vendor/etc|/data/vendor/thermal|decrypt|encrypt|cipher|aes|key|iv|sconfig|thermal_message|temp_state|nolimits|boost|cgame|mgame|tgame|\[|algo_type|ss$|monitor|virtual' "$OUT/mi_thermald.strings.txt" | head -n 400 > "$OUT/mi_thermald.strings_interesting.txt"
say "== disassembler availability"
sudo apt-get install -y -qq binutils-aarch64-linux-gnu >/dev/null 2>&1 && say "binutils-aarch64 installed" || say "binutils-aarch64 NOT installed"
which aarch64-linux-gnu-objdump >> "$LOG" 2>&1
if command -v aarch64-linux-gnu-objdump >/dev/null 2>&1; then
  aarch64-linux-gnu-objdump -d -j .text --no-show-raw-insn "$M" 2>/dev/null | head -n 60000 > "$OUT/mi_thermald.disasm.txt"
  aarch64-linux-gnu-objdump -s -j .rodata -j .data.rel.ro "$M" 2>/dev/null | head -n 20000 > "$OUT/mi_thermald.rodata.txt"
  aarch64-linux-gnu-objdump -R "$M" 2>/dev/null | head -n 2000 > "$OUT/mi_thermald.relocs.txt"
fi
say "== key search (offline brute force on blocks 1 of every encrypted conf; read-only, local to the runner)"
pip install -q cryptography >> "$LOG" 2>&1 || say "pip cryptography failed"
cat > "$OUT/tryfind.py" <<'PY'
import os, re, sys, hashlib, itertools
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
conf = sys.argv[1]; binp = sys.argv[2]; extra = sys.argv[3:]
encs = {f: open(os.path.join(conf, f), "rb").read() for f in os.listdir(conf) if f.startswith("thermal-") and f.endswith(".conf")}
encs = {f: b for f, b in encs.items() if not all(32 <= x < 127 or x in (9, 10, 13) for x in b[:64])}
print("encrypted files:", len(encs))
def good(b):  # 16 plaintext bytes look like config text
    return sum(1 for x in b if 32 <= x < 127 or x in (9, 10, 13)) >= 16
blobs = [open(binp, "rb").read()] + [open(p, "rb").read() for p in extra if os.path.isfile(p)]
cands = {}
def add(k, why):
    if len(k) in (16, 24, 32) and k not in cands: cands[k] = why
for bi, data in enumerate(blobs):
    n = len(data)
    for off in range(0, n - 32):
        for L in (16, 32):
            add(data[off:off + L], f"raw@{bi}:{off:x}/{L}")
    # printable strings -> raw, md5, sha1[:16], sha256, padded
    for m in re.finditer(rb"[ -~]{4,128}", data):
        s = m.group(0)
        for L in (16, 24, 32):
            if len(s) >= L: add(s[:L], f"str@{bi}:{m.start():x}/{L}")
            add(s.ljust(L, b"\0")[:L], f"strpad@{bi}:{m.start():x}/{L}")
        add(hashlib.md5(s).digest(), f"md5(str@{bi}:{m.start():x})")
        add(hashlib.sha256(s).digest(), f"sha256(str@{bi}:{m.start():x})")
        add(hashlib.sha1(s).digest()[:16], f"sha1(str@{bi}:{m.start():x})")
        add(hashlib.md5(s).hexdigest().encode()[:16], f"md5hex16(str@{bi}:{m.start():x})")
        add(hashlib.md5(s).hexdigest().encode(), f"md5hex32(str@{bi}:{m.start():x})")
print("candidate keys:", len(cands))
test = list(encs.items())[:3]
hits = []
for k, why in cands.items():
    ok = True
    for f, b in test:
        c0, c1 = b[0:16], b[16:32]
        try:
            e = Cipher(algorithms.AES(k), modes.ECB()).decryptor(); p_ecb = e.update(c1)
            e2 = Cipher(algorithms.AES(k), modes.CBC(c0)).decryptor(); p_cbc = e2.update(c1)
        except Exception:
            ok = False; break
        if good(p_ecb): hits.append((why, "ECB-block1", f, p_ecb))
        if good(p_cbc): hits.append((why, "CBC-block1(any IV)", f, p_cbc))
print("hits:", len(hits))
seen = set()
for h in hits[:20]:
    print(h[0], h[1], h[2], h[3])
open(os.path.join(os.path.dirname(conf), "tryfind_hits.txt"), "w").write("\n".join(f"{h[0]}\t{h[1]}\t{h[2]}\t{h[3]!r}" for h in hits) + "\n")
PY
python3 "$OUT/tryfind.py" "$OUT/conf" "$OUT/bin/$M" "$OUT/bin/lib64_libcrypto_data.so" 2>&1 | tee -a "$LOG" | tail -n 40
cd "$HERE" && tar -czf thermal_out.tar.gz thermal_out && ls -l thermal_out.tar.gz
