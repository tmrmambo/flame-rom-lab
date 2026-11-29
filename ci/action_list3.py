import csv, json, os, collections
R = r"C:\Users\mujica\flame-lab"
act = json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))
for o in act:
    if o["pkg"] == "com.xiaomi.joyose":
        o["action"] = "SILENCE-PATCH"; o["why"] = "V12: keep, patch only network code (CloudStrategy f/h.java, teg/config/f, control/n.java); SD said delete: conflict resolved by V12 (deleting loses boosts AND caps, 14 perms used by mms/aicr)"
fields = ["pkg","part","path","net","plat","uid","action","why","src","verdict","owner"]
w = csv.DictWriter(open(r"C:\Users\mujica\Pictures\flame\action_list.csv", "w", newline="", encoding="utf-8-sig"), fieldnames=fields, extrasaction="ignore")
w.writeheader(); w.writerows(sorted(act, key=lambda x: (x["action"], x["net"] != "Y", x["pkg"])))
json.dump(act, open(os.path.join(R, "analysis", "action_list.json"), "w"), ensure_ascii=False)
c = collections.Counter(o["action"] for o in act)
print(dict(c))
print("SILENCE-PATCH:", ", ".join(o["pkg"] for o in act if o["action"] == "SILENCE-PATCH"))
print("DELETE total:", sum(1 for o in act if o["action"] == "DELETE"))
