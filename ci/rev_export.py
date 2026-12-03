import json, os, csv, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
fam = json.load(open(os.path.join(R, "analysis", "family_hits.json"), encoding="utf-8"))
act = {o["pkg"]: o for o in json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))}
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
ACT = {"DELETE":"删除","SILENCE-PATCH":"保留+改APK","SILENCE-OVERRIDE":"保留+override","KEEP":"保留"}
rows = []
for p, d in fam.items():
    r = inv.get(p, {}); a = act.get(p, {})
    n = {k: len(v) for k, v in d.items()}
    sdk = []
    if n.get("ONETRACK", 0) >= 4: sdk.append("OneTrack SDK")
    if n.get("AD", 0) >= 1: sdk.append("小米广告域名")
    if n.get("MISTAT", 0) >= 1: sdk.append("MiStat")
    if n.get("DATACOLLECT", 0) >= 1: sdk.append("data.sec 收集")
    if n.get("CLOUDCTRL", 0) >= 1: sdk.append("sec/云控域名")
    if n.get("FIREBASE", 0) >= 1: sdk.append("Firebase")
    rows.append([ACT.get(a.get("action"), "(非我方268: 谷歌/高通/其他)"), p, (r.get("part", "") + r.get("path", "")), "Y" if r.get("internet") == "1" else "n", r.get("sharedUserId", ""), r.get("boot_receiver", ""), r.get("persistent", ""),
                 "+".join(sdk), " ".join(f"{k}={v}" for k, v in n.items()), " ; ".join(sorted({h for v in d.values() for h in v}))[:600]])
o = {"保留":0, "保留+override":1, "保留+改APK":2, "(非我方268: 谷歌/高通/其他)":3, "删除":4}
rows.sort(key=lambda x: (o.get(x[0], 9), x[1]))
with open(r"C:\Users\mujica\Pictures\flame\reverse_scan.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["当前处理", "包名", "位置", "联网权限", "共享uid", "开机接收器", "常驻", "命中类型", "各类域名数", "命中的域名"]); w.writerows(rows)
import shutil; shutil.copy(os.path.join(R, "analysis", "vendor_hosts.csv"), r"C:\Users\mujica\Pictures\flame\host_to_packages.csv")
print("rows", len(rows))
for r in rows:
    if r[0] in ("保留", "(非我方268: 谷歌/高通/其他)") and r[7]:
        print(r[0][:6], r[1], "| net", r[3], "| uid", r[4] or "-", "| boot", r[5], "| pers", r[6], "|", r[7], "|", r[8])
