import os, json, re, collections, math
R = r"C:\Users\mujica\flame-lab\assets_out"
# 1) thermal confs: text or binary?
d = os.path.join(R, "files", "vendor", "etc")
print("== thermal conf: head bytes + entropy")
for f in sorted(os.listdir(d)):
    if not f.startswith("thermal") or not f.endswith(".conf"): continue
    b = open(os.path.join(d, f), "rb").read()
    c = collections.Counter(b); n = len(b)
    ent = -sum(v / n * math.log2(v / n) for v in c.values()) if n else 0
    printable = sum(1 for x in b if 32 <= x < 127 or x in (9, 10, 13)) / max(n, 1)
    print(f"  {f:28s} {n:6d}B entropy={ent:4.2f} printable={printable:4.2f} head={b[:12].hex()}")
# 2) Joyose flame-ish default_cloud: which model dirs exist for this SoC / device?
jb = os.path.join(R, "apk", "joyose", "x", "assets")
print("\n== top-level default_cloud.json keys")
j = json.load(open(os.path.join(jb, "default_cloud.json"), encoding="utf-8"))
def walk(o, depth=0, maxd=2, pre=""):
    if isinstance(o, dict):
        for k, v in list(o.items())[:40]:
            t = type(v).__name__; ln = len(v) if hasattr(v, "__len__") else ""
            print("  " * (depth + 1) + f"{k}: {t} {ln}")
            if depth < maxd and isinstance(v, (dict, list)): walk(v, depth + 1, maxd)
    elif isinstance(o, list):
        for x in o[:3]:
            if isinstance(x, (dict, list)): walk(x, depth + 1, maxd)
            else: print("  " * (depth + 1) + repr(x)[:100])
walk(j, 0, 2)
