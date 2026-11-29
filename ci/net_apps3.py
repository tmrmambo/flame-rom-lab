import json, os, collections, csv
R = r"C:\Users\mujica\flame-lab"
out = json.load(open(os.path.join(R, "analysis", "net_apps_class.json"), encoding="utf-8"))
tier = {}
for r in csv.DictReader(open(os.path.join(R, "analysis", "PLAN_SIGNING.csv"), encoding="utf-8")):
    tier[r["target"]] = r["tier"]
A = [o for o in out if o["cls"].startswith("A-")]
print("A total", len(A), "| OK:", sum(1 for o in A if "DELETE-OK" in o["ver"] and "GUARDED" not in o["ver"]),
      "| GUARDED:", sum(1 for o in A if "DELETE-GUARDED" in o["ver"]), "| round1/plan only:", sum(1 for o in A if not o["src"] or o["src"] == "round1"))
print("A by planned tier:", dict(collections.Counter(tier.get(o["pkg"], "none") for o in A)))
print("A that share android.uid.* :", sum(1 for o in A if (o["uid"] or "").startswith("android.uid")))
print("A with boot receiver:", sum(1 for o in A if o["boot"] == "1"))
print()
print("A packages NOT yet in plan tiers (judged by signing round only):")
for o in sorted(A, key=lambda o: o["pkg"]):
    if o["pkg"] not in tier:
        print("  ", o["pkg"], o["src"], o["ver"], "PLAT" if o["plat"] else "")
print()
print("A where verdict is guarded AND shares system uid (higher care):")
for o in sorted(A, key=lambda o: o["pkg"]):
    if "GUARDED" in o["ver"] and (o["uid"] or "").startswith("android.uid"):
        print("  ", o["pkg"], o["uid"], o["src"])
