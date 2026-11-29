import csv, os
R = r"C:\Users\mujica\flame-lab"
want = ['com.android.camera','com.android.contacts','com.android.mms','com.android.providers.calendar','com.android.thememanager',
        'com.mi.globallayout','com.miui.core','com.miui.misound','com.android.devicediagnostics','com.xiaomi.misettings','com.xiaomi.barrage',
        'miui.systemui.plugin','com.tencent.soter.soterserver','com.trustonic.telecoms.setup','com.android.dynsystem','com.android.shell']
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] in want and int(r["size"] or 0) > 0 and r["package"] not in inv:
        inv[r["package"]] = r
lines = []
for p in want:
    r = inv.get(p)
    if not r: print("MISSING", p); continue
    lines.append(f'{r["part"]}|{r["path"]}|{p}')
open(os.path.join(R, "analysis", "jadx_targets4.txt"), "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
print(len(lines)); print("\n".join(lines))
