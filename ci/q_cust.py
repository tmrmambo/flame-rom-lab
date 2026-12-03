import os, re
J = r"C:\Users\mujica\flame-lab\jadx_src"
def find(lab, name):
    for dp, dn, fn in os.walk(os.path.join(J, lab)):
        if name in fn: return os.path.join(dp, name)
p = find("services", "SystemConfig.java")
L = open(p, encoding="utf-8", errors="replace").read().split("\n")
print("SystemConfig:", p.replace(J, ""), len(L))
for i, l in enumerate(L):
    if "customized" in l.lower():
        print(f"{i+1}: {l.strip()[:200]}")
for i, l in enumerate(L[:]):
    if "readCustomizedPermissions" in l:
        for j in range(max(0, i - 6), min(len(L), i + 8)): print(f"   {j+1}: {L[j].rstrip()[:190]}")
        break
q = find("miui-services", "SystemConfigImpl.java")
print("\nSystemConfigImpl:", (q or "").replace(J, ""))
if q:
    M = open(q, encoding="utf-8", errors="replace").read().split("\n")
    for i, l in enumerate(M):
        if re.search(r"readCustomizedPermissions|IS_INTERNATIONAL|sha256|digest|mCustomized|getCustomized|fromPartition|partition", l, re.I) or (40 <= i <= 100 and l.strip()):
            if 38 <= i <= 110: print(f"{i+1}: {l.rstrip()[:200]}")
