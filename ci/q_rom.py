import csv, json
csv.field_size_limit(10**8)
for r in csv.DictReader(open(r"C:\Users\mujica\flame-lab\bundle\meta\inventory.csv", encoding="utf-8")):
    if r["package"] == "com.miui.rom": print(r["package"], r["part"] + r["path"], "size", r["size"], "uid", r["sharedUserId"] or "-", "net", r["internet"], "boot", r["boot_receiver"], "persistent", r["persistent"])
for line in open(r"C:\Users\mujica\flame-lab\bundle\meta\manifests.jsonl", encoding="utf-8", errors="replace"):
    if '"package": "com.miui.rom"' in line:
        d = json.loads(line); c = d.get("components")
        print("app_class", d.get("app_class"), "| components:", {k: len(v) for k, v in c.items()} if isinstance(c, dict) else None)
        print("perms:", [p.split(".")[-1] for p in d.get("perms", [])][:30]); break
