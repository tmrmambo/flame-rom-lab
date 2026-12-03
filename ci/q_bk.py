import os, re, csv, json
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
def show(path, pats, width=900, maxn=14):
    t = open(path, encoding="utf-8", errors="replace").read()
    n = 0
    for p in pats:
        for m in re.finditer(p, t):
            s = max(0, m.start() - 150); print("  ..." + re.sub(r"\s+", " ", t[s:s + width]) + "\n"); n += 1
            if n >= maxn: return
print("=== inventory: backup")
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] in ("com.miui.backup", "com.miui.cloudbackup"):
        print({k: r[k] for k in ("package", "part", "path", "size", "sharedUserId", "internet", "boot_receiver", "persistent")})
print("\n=== endpoints for com.miui.backup")
for line in open(os.path.join(R, "bundle", "meta", "apk_endpoints.jsonl"), encoding="utf-8"):
    try: d = json.loads(line)
    except Exception: continue
    if d.get("package") == "com.miui.backup":
        print("n_urls", d.get("n_urls"), "trackers", d.get("trackers"), "native", (d.get("native_libs") or [])[:8])
        hs = d.get("hosts") or []
        print("hosts", len(hs)); print([h for h in hs if re.search(r"xiaomi|miui|mi\.com|micloud", h)][:40])
        print("other hosts:", [h for h in hs if not re.search(r"xiaomi|miui|mi\.com|micloud", h)][:20])
print("\n=== manifest perms + components")
for line in open(os.path.join(R, "bundle", "meta", "manifests.jsonl"), encoding="utf-8", errors="replace"):
    if '"package": "com.miui.backup"' in line:
        d = json.loads(line)
        print("uid", d.get("sharedUserId"), "persistent", d.get("persistent"), "app_class", d.get("app_class"))
        print("perms:", [p.replace("android.permission.", "") for p in d.get("perms", [])])
        comps = d.get("components") or {}
        for k, v in (comps.items() if isinstance(comps, dict) else []):
            print(" ", k, len(v), [x.get("name", x) if isinstance(x, dict) else x for x in v][:12])
        break
print("\n=== Y2 report: backup / settings sections")
y2 = os.path.join(R, "reports", "Y2", "report.md")
show(y2, [r"(?i)com\.miui\.backup", r"(?i)F2\b", r"(?i)\bF1\b", r"(?i)\bF3\b"], 1100, 10)
