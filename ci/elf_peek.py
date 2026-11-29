import struct, re, sys, os
P = r"C:\Users\mujica\flame-lab\thermal_out\bin\bin_mi_thermald"
d = open(P, "rb").read()
assert d[:4] == b"\x7fELF" and d[4] == 2
shoff = struct.unpack_from("<Q", d, 0x28)[0]; shentsize, shnum, shstrndx = struct.unpack_from("<HHH", d, 0x3A)
secs = []
for i in range(shnum):
    o = shoff + i * shentsize
    name, typ, flags, addr, off, size, link, info, align, entsize = struct.unpack_from("<IIQQQQIIQQ", d, o)
    secs.append(dict(name=name, typ=typ, flags=flags, addr=addr, off=off, size=size, link=link, entsize=entsize))
shstr = secs[shstrndx]
def nm(sec, base=shstr):
    s = d[base["off"] + sec["name"]: base["off"] + base["size"]]; return s.split(b"\0", 1)[0].decode()
for s in secs: s["n"] = nm(s)
print("sections:", [(s["n"], hex(s["addr"]), s["size"]) for s in secs if s["n"]][:30])
dynsym = next(s for s in secs if s["n"] == ".dynsym"); dynstr = secs[dynsym["link"]]
imps, exps = [], []
for i in range(dynsym["size"] // 24):
    o = dynsym["off"] + i * 24
    st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from("<IBBHQQ", d, o)
    n = d[dynstr["off"] + st_name:].split(b"\0", 1)[0].decode(errors="replace")
    (imps if st_shndx == 0 else exps).append(n)
print("\nUNDEFINED imports (%d):" % len(imps))
print(" ".join(sorted(x for x in imps if x)))
print("\nneeded libs:")
dyn = next((s for s in secs if s["n"] == ".dynamic"), None)
if dyn:
    for i in range(dyn["size"] // 16):
        tag, val = struct.unpack_from("<qQ", d, dyn["off"] + i * 16)
        if tag == 1: print("  NEEDED", d[dynstr["off"] + val:].split(b"\0", 1)[0].decode())
print("\n== strings (len>=4) of interest, with file offset")
rx = re.compile(rb"thermal|\.conf|/vendor|/data|/sys/|decrypt|encrypt|cipher|aes|key|iv\b|nolimits|boost|game|scene|config|sconfig|algo|virtual|monitor|ss\b|simulated|\[|%s|openssl|EVP|sha|md5|hmac|version|read", re.I)
cnt = 0
for m in re.finditer(rb"[ -~\t]{4,200}", d):
    s = m.group(0)
    if rx.search(s):
        cnt += 1
        if cnt <= 260: print(f"{m.start():06x} {s.decode()[:150]}")
print("total interesting:", cnt)
