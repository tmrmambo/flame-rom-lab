import json, os, re, collections, csv
R = r"C:\Users\mujica\flame-lab"
idx = json.load(open(os.path.join(R, "analysis", "host_index.json"), encoding="utf-8"))
VENDOR = re.compile(r"(xiaomi|miui|\bmi\.com|\.mi\.com|micloud|mi-img|mifile|mi-fds|duokan|xmpush|mipay|mibi|\.mi\.|mgmt\.mi|\.n\.xiaomi|mistat|onetrack|\.mijia|\bmiot|zhimi|mioffice|miui\.com|miuixiaomi)", re.I)
CATS = [
 ("ADS",       r"(^|[.\-])(ad|ads|adv|advert|adsdk|adx|adserver|banner|monetiz|dsp|mediation)([.\-]|\d|$)|admob|applovin|pangle|mintegral|unity3d|ironsource|inmobi|facebook|doubleclick|ad\.intl"),
 ("TELEMETRY", r"(track|analytic|stat|metric|telemetry|onetrack|mistat|beacon|log|logs|report|upload|crash|sentry|firebase|data\.sec|dau|event|collect|sdkconfig)"),
 ("CLOUD-CTRL",r"(config|cfg|conf|cloudcontrol|cloudconfig|whitelist|mcc-|abtest|ab\.|exp\.|experiment|rule|policy|ota|update|upgrade|check|sec\.|security|api\.sec|guard)"),
 ("ACCOUNT/CLOUD", r"(account|passport|micloud|cloud|sync|backup|i\.mi\.com|find|device)"),
 ("PUSH",      r"(push|xmpush|xmsf|fcm|mipush|resolver)"),
 ("STORE/PAY", r"(market|store|shop|pay|mibi|mipay|appstore|getapps|app\.mi|game)"),
 ("CONTENT",   r"(theme|wallpaper|weather|news|video|music|cdn|static|img|image|font|resource|download|dl\.)"),
]
cats = [(n, re.compile(p, re.I)) for n, p in CATS]
def cat(h):
    for n, rg in cats:
        if rg.search(h): return n
    return "OTHER"
rows = []
for h, v in idx.items():
    if not VENDOR.search(h): continue
    pk = sorted({(l.split()[0] if l.split() and not l.startswith("/") else l) for k, l, p in v if k == "apk" and l})
    nat = sorted({os.path.basename(p) for k, l, p in v if k in ("elf", "jar")})
    rows.append((h, cat(h), pk, nat))
print("vendor-owned hosts:", len(rows), "| by category:", dict(collections.Counter(r[1] for r in rows)))
json.dump(rows, open(os.path.join(R, "analysis", "vendor_hosts.json"), "w", encoding="utf-8"), ensure_ascii=False)
with open(os.path.join(R, "analysis", "vendor_hosts.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["host", "guess_category", "n_apk", "apks", "native_or_jar"])
    for h, c, pk, nat in sorted(rows, key=lambda r: (r[1], -len(r[2]), r[0])): w.writerow([h, c, len(pk), " ".join(pk), " ".join(nat)])
# per-package: how many telemetry/ads/cloud-ctrl hosts
per = collections.defaultdict(lambda: collections.defaultdict(set))
for h, c, pk, nat in rows:
    for p in pk: per[p][c].add(h)
print("\nper-package vendor-host counts (ADS / TELEMETRY / CLOUD-CTRL / ACCOUNT-CLOUD / PUSH / STORE / CONTENT / OTHER):")
order = ["ADS","TELEMETRY","CLOUD-CTRL","ACCOUNT/CLOUD","PUSH","STORE/PAY","CONTENT","OTHER"]
tot = sorted(per.items(), key=lambda kv: -sum(len(x) for x in kv[1].values()))
for p, d in tot[:70]:
    print(f"  {p:44s} " + " ".join(f"{len(d.get(c,()))}" for c in order) + f"   (sum {sum(len(x) for x in d.values())})")
print("\nnative/jar files with vendor hosts:")
nat_ct = collections.Counter()
for h, c, pk, nat in rows:
    for n in nat: nat_ct[n] += 1
for n, c in nat_ct.most_common(40): print("  ", c, n)
