#!/usr/bin/env bash
# Two blind-spot fills for the perf-cloud-control investigation (PERF_BASELINE_DRAFT.md sec.4 #1/#3 and sec.6.3):
#   A) real kernel thermal trip-point temperatures: pull vendor_boot's dtb (+ dtbo.img) and decompile with dtc,
#      grep for thermal-zone/trips/trip nodes.
#   B) charging-HAL blind spot: mount super.img (vendor partition) like the other deep-analysis jobs, pull out
#      the specific charging-related vendor binaries/.ko modules that were never extracted before, run strings
#      with both a full dump and a targeted charge-limit keyword grep.
# usage: trippoint_charginghal_job.sh <firmware_url>
set -uo pipefail
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
OUT="$HERE/trippoint_charginghal_out"; mkdir -p "$OUT/dtb" "$OUT/charginghal" "$OUT/meta"
W="$HOME/work"; mkdir -p "$W"; cd "$W"

echo "::group::setup_tools (simg2img/lpunpack/etc, same as every other deep-analysis job) + dtc"
bash "$HERE/ci/setup_tools.sh"
sudo apt-get install -y -qq device-tree-compiler 2>&1 | tail -n 3
command -v simg2img lpunpack dtc
echo "::endgroup::"

echo "::group::download firmware (full package this time: super + boot + vendor_boot + dtbo)"
aria2c -x16 -s16 -k8M --file-allocation=none --summary-interval=0 --console-log-level=warn -o fw.tgz "$1" || { echo "DOWNLOAD FAILED"; exit 1; }
tar -xzf fw.tgz --strip-components=1 --wildcards '*/images/super.img' '*/images/boot.img' '*/images/vendor_boot.img' '*/images/dtbo.img'
rm -f fw.tgz
ls -l images/ | tee "$OUT/meta/images_ls.txt"
echo "::endgroup::"

#### PART A — DTB / DTBO trip points ####
echo "::group::part A: unpack boot/vendor_boot, pull the real dtb, decode dtbo.img"
curl -fsSL --retry 3 "https://android.googlesource.com/platform/system/tools/mkbootimg/+/refs/heads/main/unpack_bootimg.py?format=TEXT" | base64 -d > "$BIN/unpack_bootimg.py"
for b in boot vendor_boot; do
  python3 "$BIN/unpack_bootimg.py" --boot_img "images/$b.img" --out "bi_$b" --format=mkbootimg > "$OUT/meta/${b}_header.txt" 2>&1
  ls -l "bi_$b" > "$OUT/meta/${b}_parts.txt"
  for f in "bi_$b"/dtb "bi_$b"/second "bi_$b"/recovery_dtbo; do
    [ -s "$f" ] || continue
    cp "$f" "$OUT/dtb/${b}_$(basename "$f")"
    file -b "$f" > "$OUT/meta/${b}_$(basename "$f")_file.txt"
    xxd -l 64 "$f" >> "$OUT/meta/${b}_$(basename "$f")_file.txt"
  done
done
cp images/dtbo.img "$OUT/dtb/dtbo.img" 2>/dev/null || echo "no dtbo.img in package"
[ -f "$OUT/dtb/dtbo.img" ] && { file -b "$OUT/dtb/dtbo.img" > "$OUT/meta/dtbo_file.txt"; xxd -l 64 "$OUT/dtb/dtbo.img" >> "$OUT/meta/dtbo_file.txt"; }
echo "::endgroup::"

echo "::group::part A: split every concatenated FDT blob by its own d00dfeed magic + totalsize field, decompile each with dtc"
python3 - "$OUT/dtb" <<'PYEOF'
import os, struct, sys
d = sys.argv[1]
MAGIC = b"\xd0\x0d\xfe\xed"
targets = [f for f in os.listdir(d) if f.endswith(('.img',)) or '_dtb' in f or '_second' in f or '_dtbo' in f]
manifest = []
for name in sorted(targets):
    p = os.path.join(d, name)
    data = open(p, 'rb').read()
    offs = []
    start = 0
    while True:
        i = data.find(MAGIC, start)
        if i == -1: break
        offs.append(i); start = i + 4
    n = 0
    for i in offs:
        if i + 8 > len(data): continue
        total = struct.unpack('>I', data[i+4:i+8])[0]
        if total <= 0 or i + total > len(data) + 4096: continue  # sanity
        blob = data[i:i+total]
        out = os.path.join(d, f"{name}.fdt{n}.dtb")
        open(out, 'wb').write(blob)
        manifest.append((name, n, i, total, out))
        n += 1
    print(f"{name}: {len(data)} bytes, {n} FDT blob(s) found at offsets {offs[:n]}")
with open(os.path.join(d, "_split_manifest.txt"), "w") as f:
    for row in manifest:
        f.write(" ".join(str(x) for x in row) + "\n")
PYEOF
cd "$OUT/dtb"
for f in *.fdt*.dtb; do
  [ -s "$f" ] || continue
  dtc -q -I dtb -O dts -o "${f%.dtb}.dts" "$f" 2>"${f%.dtb}.dtc_err.txt" && echo "decoded $f" || echo "FAILED decode $f (see ${f%.dtb}.dtc_err.txt)"
done
cd "$W"
echo "::endgroup::"

echo "::group::part A: pull out every thermal-zone node + any trip-point line across all decoded dts"
{
for f in "$OUT/dtb"/*.dts; do
  [ -s "$f" ] || continue
  echo "===== $f ====="
  awk '/thermal-zones|thermal-zone@|-thermal {|trips {|trip-point|trip@/{p=1} p{print} /^\t{0,3}};?$/{if(p && /};/ && depth<=0) p=0}' "$f" 2>/dev/null | head -n 400
done
} > "$OUT/dtb/thermal_nodes_extract.txt" 2>&1
grep -r -n -i -E 'thermal-zone|trip-point|trips\b|critical|hot|passive' "$OUT"/dtb/*.dts 2>/dev/null | grep -v '^\s*$' > "$OUT/dtb/thermal_grep_all.txt" || true
wc -l "$OUT/dtb"/*.dts "$OUT/dtb/thermal_grep_all.txt" 2>/dev/null
echo "::endgroup::"

#### PART B — charging HAL blind spot ####
echo "::group::part B: unpack super.img, mount every _a partition read-only (same as prep_mount.sh)"
simg2img images/super.img super.raw && rm -f images/super.img images/boot.img images/vendor_boot.img images/dtbo.img
mkdir -p parts && lpunpack super.raw parts >/dev/null 2>&1; rm -f super.raw
sudo mkdir -p /mnt/lab
for img in parts/*_a.img; do
  [ -s "$img" ] || continue
  n=$(basename "$img" _a.img); sudo mkdir -p "/mnt/lab/$n"
  if file -b "$img" | grep -q EROFS; then T=erofs; O=loop,ro; else T=ext4; O=loop,ro,noload; fi
  sudo mount -t "$T" -o "$O" "$img" "/mnt/lab/$n" && echo "mounted $n ($T)" || echo "MOUNT FAILED $n"
done
echo "::endgroup::"

echo "::group::part B: pull the never-extracted charging binaries, strings-analyze each"
TARGETS=(
  "vendor/bin/hw/vendor.xiaomi.hardware.micharge-service"
  "vendor/bin/hw/android.hardware.health-service.qti"
  "vendor/bin/hw/android.hardware.usb-service.qti"
  "vendor/bin/hw/android.hardware.usb.gadget-service.qti"
  "vendor_dlkm/lib/modules/qti_battery_charger_main.ko"
  "vendor_dlkm/lib/modules/charger-ulog-glink.ko"
  "vendor/etc/charger_diag.cfg"
)
KW='limit|cap[a-z]*|80%|health|protect|current_max|voltage_max|charg|jeita|taper|fcc\b|cv_|battery|thermal|throttl'
for t in "${TARGETS[@]}"; do
  src="/mnt/lab/$t"
  base=$(basename "$t")
  if [ -f "$src" ]; then
    cp "$src" "$OUT/charginghal/$base"
    { echo "== $t ($(stat -c %s "$src") bytes)"; file -b "$src"; } > "$OUT/charginghal/${base}.info.txt"
    strings -n 5 "$src" > "$OUT/charginghal/${base}.strings.txt" 2>/dev/null
    grep -iE "$KW" "$OUT/charginghal/${base}.strings.txt" > "$OUT/charginghal/${base}.hits.txt" 2>/dev/null
    echo "pulled $t: $(wc -l < "$OUT/charginghal/${base}.strings.txt") strings, $(wc -l < "$OUT/charginghal/${base}.hits.txt") keyword hits"
  else
    echo "MISSING $src" | tee "$OUT/charginghal/${base}.MISSING.txt"
  fi
done
# also binder/AIDL interface descriptor strings for IMiCharge specifically, wherever they show up
grep -r -l -i "IMiCharge\|vendor.xiaomi.hardware.micharge" /mnt/lab 2>/dev/null | sort -u > "$OUT/meta/imicharge_referencing_files.txt" || true
echo "::endgroup::"

sudo chown -R "$(id -u):$(id -g)" "$OUT"
du -sh "$OUT"/* | sed 's#^#size #'
cd "$HERE"; tar -czf trippoint_charginghal_out.tar.gz trippoint_charginghal_out && ls -l trippoint_charginghal_out.tar.gz
