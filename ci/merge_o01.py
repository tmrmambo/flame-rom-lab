import json, os
R = r"C:\Users\mujica\flame-lab"
main_p = os.path.join(R, "analysis", "patches", "com.miui.securitycenter.json")
opt_p = os.path.join(R, "analysis", "patches", "com.miui.securitycenter.optional.json")
main = json.load(open(main_p, encoding="utf-8"))
opt = json.load(open(opt_p, encoding="utf-8"))
ids = {p.get("id") for p in main["patches"]}
added = []
for p in opt["patches"]:
    if p.get("id") in ids:
        print("already present, skip:", p.get("id")); continue
    main["patches"].append(p); added.append(p.get("id"))
main["note"] = main.get("note", "") + " | O01 merged 2026-12-22 (owner: fix 'Install via USB' switch, use it)."
json.dump(main, open(main_p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("merged", added, "-> total patches now", len(main["patches"]))
