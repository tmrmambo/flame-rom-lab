import csv, glob, os, re, collections, json
R = r"C:\Users\mujica\flame-lab"
inv = list(csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")))
print("inventory rows:", len(inv))
rows = [r for r in inv if r["package"]]
print("with package:", len(rows), "| internet=1:", sum(1 for r in rows if r["internet"] == "1"))

def vendor(p):
    if re.match(r"(com\.qualcomm|com\.qti|vendor\.qti|org\.codeaurora|com\.quicinc|qti\.)", p): return "Qualcomm"
    if re.match(r"(com\.google|com\.android\.vending|com\.android\.chrome|com\.google\.android)", p): return "Google"
    if re.match(r"(com\.xiaomi|com\.miui|com\.mi\.|com\.mi$|miui\.|com\.lbe\.security\.miui|com\.milink|com\.bsp|com\.longcheertel|com\.silead|com\.goodix|com\.fingerprints|com\.mfashiongallery|com\.miui)", p): return "Xiaomi"
    if re.match(r"(com\.android\.|android\.|com\.mediatek|com\.debug)", p): return "AOSP/maybe-Xiaomi-modified"
    return "Third-party"

# plan decisions (PLAN_TIERS = rule-based tiers, PLAN_SIGNING = same + signer)
plan = {}
for r in csv.DictReader(open(os.path.join(R, "analysis", "PLAN_SIGNING.csv"), encoding="utf-8")):
    plan[r["target"]] = r
# all ledgers (merged first round + signing round)
led = collections.defaultdict(list)
def add(path, tag):
    try:
        for r in csv.DictReader(open(path, encoding="utf-8")):
            t = (r.get("target") or "").strip()
            if t: led[t].append((tag, r.get("verdict", "").strip()))
    except Exception as e:
        print("ledger err", path, e)
add(os.path.join(R, "analysis", "ledger_merged.csv"), "round1")
for d in ["SA", "SB", "SC1", "SC2", "SD", "SE1", "SE2", "SF"]:
    add(os.path.join(R, "reports", d, "ledger.csv"), d)

def find_in(d, pkg):
    # exact, or ledger target that starts with pkg followed by non-word (e.g. 'pkg (file.apk)' or 'pkg/.Class' or 'pkg thing')
    if pkg in d: return d[pkg]
    out = []
    for k, v in d.items():
        if k.startswith(pkg) and (len(k) == len(pkg) or not re.match(r"[\w]", k[len(pkg)])):
            out += v if isinstance(v, list) else [v]
    return out

net = [r for r in rows if r["internet"] == "1"]
seen = set(); res = []
for r in net:
    pkg = r["package"]
    key = (pkg, r["part"])
    if key in seen: continue
    seen.add(key)
    path = r["path"]
    # removable by user? system partitions => not uninstallable by user; data-app are in /product/data-app (still system, uninstallable per user via pm uninstall --user 0 only)
    kind = "data-app" if "/data-app/" in path else ("priv-app" if r["priv_app"] == "1" or "/priv-app/" in path else "app")
    pl = plan.get(pkg)
    lv = find_in(led, pkg)
    res.append(dict(pkg=pkg, part=r["part"], path=path, kind=kind, vendor=vendor(pkg), uid=r["sharedUserId"], persistent=r["persistent"],
                    boot=r["boot_receiver"], n_urls=r["n_urls"], plan=(pl["tier"] + ":" + pl["action"]) if pl else "",
                    verdicts=";".join(sorted(set(f"{a}={b}" for a, b in lv)))))
json.dump(res, open(os.path.join(R, "analysis", "net_apps.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
w = csv.writer(open(os.path.join(R, "analysis", "net_apps.csv"), "w", newline="", encoding="utf-8"))
w.writerow(["package", "part", "kind", "vendor", "uid", "persistent", "boot_receiver", "n_urls", "plan", "ledger_verdicts", "path"])
for x in sorted(res, key=lambda x: (x["vendor"], x["pkg"])):
    w.writerow([x["pkg"], x["part"], x["kind"], x["vendor"], x["uid"], x["persistent"], x["boot"], x["n_urls"], x["plan"], x["verdicts"], x["path"]])

print("networked packages (unique pkg+part):", len(res))
print("by vendor:", dict(collections.Counter(x["vendor"] for x in res)))
print("by kind:", dict(collections.Counter(x["kind"] for x in res)))
def bucket(x):
    p = x["plan"]; v = x["verdicts"]
    if p: return "plan:" + p.split(":")[1]
    if v: return "ledger-only"
    return "NOT-JUDGED"
for ven in ["Xiaomi", "AOSP/maybe-Xiaomi-modified", "Third-party", "Google", "Qualcomm"]:
    sub = [x for x in res if x["vendor"] == ven]
    print(f"--- {ven}: {len(sub)}", dict(collections.Counter(bucket(x) for x in sub)))
