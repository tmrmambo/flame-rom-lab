import os, re
R = r"C:\Users\mujica\flame-lab\btapex_out"
def find(name):
    for dp, dn, fn in os.walk(os.path.join(R, "matched")):
        if name in fn: return os.path.join(dp, name)
p = find("MiuiBluetoothRestrictStateManager.java")
L = open(p, encoding="utf-8", errors="replace").read().splitlines()
print("lines:", len(L))
for i in range(0, 245):
    t = L[i].rstrip()
    if t.strip() == "" or t.strip().startswith(("import ", "/* JADX")): continue
    print(f"{i+1:4d}: {t[:200]}")
