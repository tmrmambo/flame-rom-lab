import os, re
J = r"C:\Users\mujica\flame-lab\jadx_src\services\sources\com\android\server\pm"
def show(rel, a, b):
    p = os.path.join(J, *rel.split("/"))
    L = open(p, encoding="utf-8", errors="replace").read().split("\n")
    print(f"----- {rel} {a}-{b} (of {len(L)})")
    for i in range(a - 1, min(b, len(L))): print(f"{i+1}: {L[i].rstrip()[:200]}")
show("ScanPackageUtils.java", 165, 190)
show("permission/PermissionManagerServiceImpl.java", 6380, 6410)
# where canJoinSharedUserId is called + seinfo assignment
for dp, dn, fn in os.walk(J):
    for f in fn:
        if not f.endswith(".java"): continue
        p = os.path.join(dp, f)
        L = open(p, encoding="utf-8", errors="replace").read().split("\n")
        for i, l in enumerate(L):
            if re.search(r"canJoinSharedUserId|assignSeInfoValue|isCustomizedAllow", l):
                print(f"{os.path.relpath(p, J).replace(chr(92), '/')}:{i+1}: {l.strip()[:190]}")
