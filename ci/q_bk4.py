import os, csv, re
R = r"C:\Users\mujica\flame-lab"
rows = []
for line in open(os.path.join(R, "bundle", "meta", "components.tsv"), encoding="utf-8"):
    f = line.rstrip("\n").split("\t")
    if len(f) >= 5 and f[2] == "com.miui.backup": rows.append(f)
print("components of com.miui.backup:", len(rows))
for f in rows:
    kind, name = f[3], f[4]
    en = f[5] if len(f) > 5 else ""
    perm = f[8] if len(f) > 8 else ""
    act = f[9] if len(f) > 9 else ""
    if kind in ("service", "receiver", "provider") or re.search(r"cloud|account|sync|auth|push|job", name, re.I):
        print(f"  {kind:8s} {name.replace('com.miui.backup.',''):55s} exp={en:5s} perm={perm[:40]} act={act[:70]}")
