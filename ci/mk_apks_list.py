import csv, os, shutil
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
PK = ["com.android.camera", "com.android.thememanager", "com.miui.core", "com.miui.home", "com.miui.securitycenter", "com.miui.securitycore",
      "com.xiaomi.misettings", "com.xiaomi.phone", "miui.systemui.plugin", "com.miui.powerkeeper", "com.lbe.security.miui"]
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
lines = ["system|/system/priv-app/HTMLViewer/HTMLViewer.apk".replace("system|/system", "system|/system", 1)]
tot = 0
for p in PK:
    r = inv[p]; lines.append(f"{r['part']}|{r['path']}"); tot += int(r["size"])
    print(f"{p:28s} {r['part']:11s} {r['path']:75s} {int(r['size'])/1e6:7.1f} MB  uid={r['sharedUserId'] or '-'}")
open(os.path.join(R, "analysis", "apks_list.txt"), "w", encoding="utf-8", newline="\n").write("\n".join(lines[1:]) + "\n")
print("total MB", tot / 1e6)
du = shutil.disk_usage(R); print("free GB on C:", du.free / 1e9)
