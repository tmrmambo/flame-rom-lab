import os, re
J = r"C:\Users\mujica\flame-lab\jadx_src"
rg = re.compile(r"CustomizedPermissionAllowlist|getCustomizedPermission|isCustomizedPermission|CustomizedPermission")
for lab in ("services", "miui-services", "miui-framework"):
    for dp, dn, fn in os.walk(os.path.join(J, lab)):
        for f in fn:
            if not f.endswith(".java"): continue
            p = os.path.join(dp, f)
            try: L = open(p, encoding="utf-8", errors="replace").read().split("\n")
            except Exception: continue
            hits = [i for i, l in enumerate(L) if rg.search(l)]
            if hits and f not in ("SystemConfigImpl.java",):
                print(f"##### {lab}/{os.path.relpath(p, os.path.join(J, lab)).replace(chr(92), '/')}  hits at {[h+1 for h in hits][:8]}")
