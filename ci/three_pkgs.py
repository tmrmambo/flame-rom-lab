import csv, json, os, re, collections
R = r"C:\Users\mujica\flame-lab"
pk = {"com.android.printspooler": "PrintSpooler", "com.miui.calculator": "Calculator", "com.xiaomi.bluetooth": "XiaomiBluetooth"}
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] in pk and r["package"] not in inv:
        inv[r["package"]] = r
for p, r in inv.items():
    print("=" * 100)
    print(p, "|", r["part"], r["path"], "| size", r["size"])
    print({k: r[k] for k in ["sharedUserId", "persistent", "priv_app", "minSdk", "targetSdk", "n_perms", "internet", "net_perms", "n_activity", "n_service", "n_receiver", "n_provider", "n_exported", "boot_receiver", "n_urls", "n_hosts", "n_native_libs"]})
    print("hosts_top:", r["hosts_top"][:300], "| trackers:", r["trackers"])
# endpoints
for line in open(os.path.join(R, "bundle", "meta", "apk_endpoints.jsonl"), encoding="utf-8"):
    try:
        o = json.loads(line)
    except Exception:
        continue
    if o.get("package") in pk:
        print("-" * 100)
        print("ENDPOINTS", o["package"], "n_urls", o.get("n_urls"), "trackers", o.get("trackers"), "native", o.get("native_libs"))
        hs = o.get("hosts") or []
        print("hosts:", hs[:60])
        us = [u for u in (o.get("urls") or []) if not re.search(r"schemas\.android|w3\.org|apache\.org|xmlpull|ns\.adobe|www\.google\.com/policies|localhost", u)]
        print("urls (filtered, up to 40):")
        for u in us[:40]: print("   ", u[:150])
# components
comp = collections.defaultdict(list)
for line in open(os.path.join(R, "bundle", "meta", "components.tsv"), encoding="utf-8"):
    f = line.rstrip("\n").split("\t")
    if len(f) >= 5 and f[2] in pk:
        comp[f[2]].append(f)
for p, v in comp.items():
    print("=" * 100)
    print("COMPONENTS", p, len(v))
    for f in v:
        print("   ", f[3], f[4][:90], "exported=", f[5] if len(f) > 5 else "", "perm=", (f[6] if len(f) > 6 else "")[:50])
