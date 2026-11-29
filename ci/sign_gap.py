import csv, glob, os, collections, json
root = r"C:\Users\mujica\flame-lab"
plan = list(csv.DictReader(open(os.path.join(root, "analysis", "PLAN_SIGNING.csv"), encoding="utf-8")))
print("plan rows:", len(plan))
print("signed_by values:", collections.Counter(r["signed_by"] for r in plan))
plat = [r for r in plan if r["signed_by"] == "platform"]
print("platform rows:", len(plat), collections.Counter(r["action"] for r in plat))
done = {}
for lab in ["SA", "SB", "SC1", "SC2", "SD", "SE1", "SE2", "SF"]:
    p = os.path.join(root, "reports", lab, "ledger.csv")
    if not os.path.exists(p):
        continue
    try:
        rows = list(csv.DictReader(open(p, encoding="utf-8")))
    except Exception as e:
        print(lab, "ERR", e); continue
    rows = [r for r in rows if r.get("target")]
    print(lab, "ledger rows:", len(rows), collections.Counter(r.get("verdict") for r in rows))
    for r in rows:
        done.setdefault(r["target"], []).append((lab, r.get("verdict")))
left = [r for r in plat if r["target"] not in done]
print("platform targets not covered by any ledger:", len(left))
for r in left:
    print(f'{r["tier"]},{r["action"]},{r["target"]},{r["part"]},{r["category"]},{r["uid"]}')
# also non-platform rows not covered
others = [r for r in plan if r["signed_by"] != "platform" and r["target"] not in done]
print("non-platform rows (not in any signing ledger):", len(others))
