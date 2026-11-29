import struct, re, os, sys, lzma, time
R = r"C:\Users\mujica\flame-lab\thermal_out"
P = os.path.join(R, "bin", "bin_mi_thermald")
d = open(P, "rb").read()

# ---------- 1. symbols from .gnu_debugdata (xz-compressed mini debug info) ----------
def sections(b):
    shoff = struct.unpack_from("<Q", b, 0x28)[0]; shentsize, shnum, shstrndx = struct.unpack_from("<HHH", b, 0x3A)
    secs = []
    for i in range(shnum):
        o = shoff + i * shentsize
        name, typ, flags, addr, off, size, link, info, align, entsize = struct.unpack_from("<IIQQQQIIQQ", b, o)
        secs.append(dict(name=name, typ=typ, addr=addr, off=off, size=size, link=link, entsize=entsize))
    ss = secs[shstrndx]
    for s in secs: s["n"] = b[ss["off"] + s["name"]:].split(b"\0", 1)[0].decode()
    return secs
secs = sections(d)
gd = next(s for s in secs if s["n"] == ".gnu_debugdata")
dbg = lzma.decompress(d[gd["off"]:gd["off"] + gd["size"]])
print("== .gnu_debugdata decompressed:", len(dbg), "bytes, ELF" if dbg[:4] == b"\x7fELF" else "not ELF")
ds = sections(dbg)
symtab = next(s for s in ds if s["n"] == ".symtab"); strt = ds[symtab["link"]]
syms = []
for i in range(symtab["size"] // 24):
    o = symtab["off"] + i * 24
    st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from("<IBBHQQ", dbg, o)
    n = dbg[strt["off"] + st_name:].split(b"\0", 1)[0].decode(errors="replace")
    syms.append((st_value, st_size, st_info & 15, n))
print("symbols:", len(syms))
for v, sz, t, n in sorted(syms):
    if n and (t in (1, 2)) and v: print(f"  {v:06x} size={sz:5d} {'FUNC' if t==2 else 'OBJ '} {n}")

# ---------- 2. pure-python AES-128 (decrypt only) + key search ----------
def gmul(a, b):
    p = 0
    for _ in range(8):
        if b & 1: p ^= a
        hi = a & 0x80; a = (a << 1) & 0xFF
        if hi: a ^= 0x1B
        b >>= 1
    return p
sbox = [0] * 256; p = q = 1
while True:
    p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
    q ^= q << 1; q ^= q << 2; q ^= q << 4; q &= 0xFF
    if q & 0x80: q ^= 0x09
    x = q ^ ((q << 1) | (q >> 7)) & 0xFF ^ ((q << 2) | (q >> 6)) & 0xFF ^ ((q << 3) | (q >> 5)) & 0xFF ^ ((q << 4) | (q >> 4)) & 0xFF
    sbox[p] = (x ^ 0x63) & 0xFF
    if p == 1: break
sbox[0] = 0x63
inv = [0] * 256
for i, v in enumerate(sbox): inv[v] = i
m9 = [gmul(i, 9) for i in range(256)]; m11 = [gmul(i, 11) for i in range(256)]; m13 = [gmul(i, 13) for i in range(256)]; m14 = [gmul(i, 14) for i in range(256)]
RC = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54]
def expand(key):
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = t[1:] + t[:1]; t = [sbox[x] for x in t]; t[0] ^= RC[i // 4 - 1]
        w.append([a ^ b for a, b in zip(w[i - 4], t)])
    return [sum(w[4 * r:4 * r + 4], []) for r in range(11)]
SR = [0, 13, 10, 7, 4, 1, 14, 11, 8, 5, 2, 15, 12, 9, 6, 3]   # inverse shift rows index map (column-major state)
def dec_block(rk, blk):
    s = [blk[i] ^ rk[10][i] for i in range(16)]
    for r in range(9, 0, -1):
        s = [inv[s[SR[i]]] for i in range(16)]
        s = [s[i] ^ rk[r][i] for i in range(16)]
        t = [0] * 16
        for c in range(0, 16, 4):
            a0, a1, a2, a3 = s[c:c + 4]
            t[c] = m14[a0] ^ m11[a1] ^ m13[a2] ^ m9[a3]
            t[c + 1] = m9[a0] ^ m14[a1] ^ m11[a2] ^ m13[a3]
            t[c + 2] = m13[a0] ^ m9[a1] ^ m14[a2] ^ m11[a3]
            t[c + 3] = m11[a0] ^ m13[a1] ^ m9[a2] ^ m14[a3]
        s = t
    s = [inv[s[SR[i]]] for i in range(16)]
    return bytes(s[i] ^ rk[0][i] for i in range(16))
# self test (FIPS-197 C.1)
k = bytes(range(16)); ct = bytes.fromhex("69c4e0d86a7b0430d8cdb78070b4c55a")
assert dec_block(expand(k), ct) == bytes.fromhex("00112233445566778899aabbccddeeff"), "AES self-test failed"
print("\nAES self-test OK")
def good(b): return sum(1 for x in b if 32 <= x < 127 or x in (9, 10, 13)) >= 15
conf = os.path.join(R, "conf")
encs = {}
for f in sorted(os.listdir(conf)):
    if f.startswith("thermal-") and f.endswith(".conf"):
        b = open(os.path.join(conf, f), "rb").read()
        if not all(32 <= x < 127 or x in (9, 10, 13) for x in b[:64]): encs[f] = b
print("encrypted conf files:", len(encs))
f0, b0 = next(iter(encs.items())); c0, c1 = b0[:16], b0[16:32]
t0 = time.time(); hits = []; seen = set(); n = 0
# candidate keys: every 16-byte window of mi_thermald and of the debug data, md5 of every string
import hashlib
cands = []
for off in range(0, len(d) - 16): cands.append((d[off:off + 16], f"raw@{off:x}"))
for m in re.finditer(rb"[ -~]{3,120}", d):
    s = m.group(0)
    cands.append((hashlib.md5(s).digest(), f"md5(str@{m.start():x})"))
    cands.append((hashlib.md5(s).hexdigest().encode()[:16], f"md5hex16(str@{m.start():x})"))
    cands.append((s[:16].ljust(16, b"\0"), f"str16(str@{m.start():x})"))
    cands.append((hashlib.sha256(s).digest()[:16], f"sha256[:16](str@{m.start():x})"))
print("candidates:", len(cands), flush=True)
for key, why in cands:
    if key in seen: continue
    seen.add(key); n += 1
    pe = dec_block(expand(key), c1)
    pc = bytes(a ^ b for a, b in zip(pe, c0))
    if good(pe): hits.append((why, "ECB", key, pe))
    if good(pc): hits.append((why, "CBC", key, pc))
    if n % 20000 == 0: print(f"  tried {n} keys, {time.time()-t0:.0f}s, hits {len(hits)}", flush=True)
print(f"done: tried {n} keys in {time.time()-t0:.0f}s; hits={len(hits)}")
for why, mode, key, pt in hits[:20]:
    print("HIT", why, mode, key.hex(), pt)
    rk = expand(key)
    # verify on every other file (same key, same mode)
    ok = 0
    for f, b in encs.items():
        pe = dec_block(rk, b[16:32]); pt2 = pe if mode == "ECB" else bytes(x ^ y for x, y in zip(pe, b[0:16]))
        ok += good(pt2)
    print("   verified on", ok, "of", len(encs), "files (block 1)")
