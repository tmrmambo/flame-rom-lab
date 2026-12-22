import csv, json
csv.field_size_limit(10**8)
for r in csv.DictReader(open(r"C:\Users\mujica\flame-lab\bundle\meta\inventory.csv", encoding="utf-8")):
    if r["package"] == "com.xiaomi.account":
        print(r["package"], r["part"] + r["path"], "size", r["size"], "uid", r["sharedUserId"] or "-", "net", r["internet"], "boot", r["boot_receiver"], "persistent", r["persistent"])
for line in open(r"C:\Users\mujica\flame-lab\bundle\meta\manifests.jsonl", encoding="utf-8", errors="replace"):
    if '"package": "com.xiaomi.account"' in line:
        d = json.loads(line)
        c = d.get("components")
        print("app_class", d.get("app_class"))
        print("components:", {k: len(v) for k, v in c.items()} if isinstance(c, dict) else None)
        print("defined_perms count:", len(d.get("defined_perms") or []))
        names = [x if isinstance(x, str) else x.get("name") for x in (d.get("defined_perms") or [])]
        print("defined_perms:", names[:15])
        break
a = {o["pkg"]: o for o in json.load(open(r"C:\Users\mujica\flame-lab\analysis\action_list.json", encoding="utf-8"))}
print("action:", a["com.xiaomi.account"])
# who else embeds the accountsdk SDK (by file count found earlier)
print()
print("who requests permissions defined by com.xiaomi.account (kept packages only):")
man = {}
for line in open(r"C:\Users\mujica\flame-lab\bundle\meta\manifests.jsonl", encoding="utf-8", errors="replace"):
    try:
        dd = json.loads(line)
    except Exception:
        continue
    if dd.get("package") and dd["package"] not in man:
        man[dd["package"]] = dd
acct_names = [x if isinstance(x, str) else x.get("name") for x in (man.get("com.xiaomi.account", {}).get("defined_perms") or [])]
for q, m in man.items():
    if q == "com.xiaomi.account":
        continue
    if a.get(q, {}).get("action") == "DELETE":
        continue
    for pm in m.get("perms") or []:
        if pm in acct_names:
            print("  ", q, "requests", pm)
