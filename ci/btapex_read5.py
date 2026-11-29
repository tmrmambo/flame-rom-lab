import os, re
R = r"C:\Users\mujica\flame-lab\btapex_out"
print("== second pass refs (19)")
for l in open(os.path.join(R, "refs_second_pass.txt"), encoding="utf-8", errors="replace"):
    print("  ", l.strip().replace("/home/runner/work/btapex/src/", "")[:215])
def find(name):
    for dp, dn, fn in os.walk(os.path.join(R, "matched")):
        if name in fn: return os.path.join(dp, name)
def ctx(name, a, b, width=215):
    p = find(name); print(f"\n----- {name} {a}-{b}")
    if not p: print("   (not kept)"); return
    L = open(p, encoding="utf-8", errors="replace").read().splitlines()
    for j in range(max(0, a - 1), min(len(L), b)):
        t = L[j].rstrip(); print(f"{j+1:5d}: {t[:width]}{'...' if len(t) > width else ''}")
# AdapterService: authority definition + the feature_all queries
p = find("AdapterService.java")
if p:
    L = open(p, encoding="utf-8", errors="replace").read().splitlines()
    print("\nAdapterService lines:", len(L))
    for i, l in enumerate(L, 1):
        if "mMiuiBluetoothContentAuthority" in l and "Uri.parse" not in l: print(f"{i:5d}: {l.strip()[:200]}")
ctx("AdapterService.java", 4598, 4660)
