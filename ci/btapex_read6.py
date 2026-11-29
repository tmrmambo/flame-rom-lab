import os, re
R = r"C:\Users\mujica\flame-lab\btapex_out"
def find(name):
    for dp, dn, fn in os.walk(os.path.join(R, "matched")):
        if name in fn: return os.path.join(dp, name)
def lines(name):
    p = find(name); return open(p, encoding="utf-8", errors="replace").read().splitlines() if p else None
def ctx(name, a, b, width=210):
    L = lines(name); print(f"\n----- {name} {a}-{b}")
    if L is None: print("   (not kept)"); return
    for j in range(max(0, a - 1), min(len(L), b)):
        t = L[j].rstrip(); print(f"{j+1:5d}: {t[:width]}{'...' if len(t) > width else ''}")
ctx("AdapterService.java", 3815, 3850)
L = lines("SoundBoxClassify.java")
print("\n===== SoundBoxClassify (whole file, trimmed) =====")
for i, l in enumerate(L, 1):
    s = l.strip()
    if s and not s.startswith(("import ", "/*", "package ")): print(f"{i:4d}: {l.rstrip()[:200]}")
ctx("RemoteDevices.java", 1432, 1452)
ctx("RemoteDevices.java", 1908, 1940)
ctx("RemoteDeviceType.java", 362, 392)
# where in ScanController/HyperAdapterService is the Apple path invoked?
L = lines("ScanController.java")
print("\n== who calls onAppleScanResult (in the APEX Java)")
for dp, dn, fn in os.walk(os.path.join(R, "matched")):
    for f in fn:
        for i, l in enumerate(open(os.path.join(dp, f), encoding="utf-8", errors="replace"), 1):
            if "onAppleScanResult" in l: print(f"   {f}:{i}: {l.strip()[:150]}")
