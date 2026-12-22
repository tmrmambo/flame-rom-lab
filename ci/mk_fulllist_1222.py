import json, os, csv, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
act = {o["pkg"]: o for o in json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))}
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
build = {}
bp = os.path.join(R, "out", "build", "build_report.json")
if os.path.exists(bp):
    for r in json.load(open(bp, encoding="utf-8")): build[r["package"]] = r
PENDING = {"com.miui.powerkeeper", "com.lbe.security.miui"}  # built but owner has not given final confirmation to use
ACT_CN = {"DELETE": "删除", "SILENCE-PATCH": "保留+改APK", "SILENCE-OVERRIDE": "保留+override", "KEEP": "保留"}
ORDER = {"DELETE": 0, "SILENCE-PATCH": 1, "SILENCE-OVERRIDE": 2, "KEEP": 3}
rows = []
for pkg, o in act.items():
    r = inv.get(pkg, {})
    a = o["action"]
    status = ACT_CN.get(a, a)
    note = o.get("why", "") or ""
    build_status = ""
    if a == "SILENCE-PATCH" or pkg in PENDING:
        b = build.get(pkg)
        if b:
            build_status = f"已签名待确认({b['patches']}补丁)" if pkg in PENDING else f"已签名已核对({b['patches']}补丁)"
        else:
            build_status = "未出包"
    rows.append([status, pkg, r.get("part", "") + r.get("path", ""), r.get("internet", ""), r.get("sharedUserId", ""), build_status, note[:300]])
rows.sort(key=lambda x: (ORDER.get(next(k for k, v in ACT_CN.items() if v == x[0]), 9), x[1]))
out_csv = r"C:\Users\mujica\Pictures\flame\full_list_20261222.csv"
os.makedirs(os.path.dirname(out_csv), exist_ok=True)
with open(out_csv, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["处理", "包名", "位置", "联网权限", "共享uid", "改APK构建状态", "说明/依据"])
    w.writerows(rows)
print("written", out_csv, len(rows), "rows")
c = collections.Counter(r[0] for r in rows)
print(dict(c))
