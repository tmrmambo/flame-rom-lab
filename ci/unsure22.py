import csv, json, os, re, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
act = json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))
todo = [o for o in act if o["action"] in ("UNSURE", "UNJUDGED")]
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
comp = collections.defaultdict(list)
for line in open(os.path.join(R, "bundle", "meta", "components.tsv"), encoding="utf-8"):
    f = line.rstrip("\n").split("\t")
    if len(f) >= 5: comp[f[2]].append(f)
XI = re.compile(r"miui|xiaomi|com\.mi\.|onetrack|analytics|firebase|umeng|getui|sentry|mistat|cloud|push|ads?\b|advert", re.I)
print(f"{len(todo)} packages UNSURE/UNJUDGED\n")
rows = []
for o in sorted(todo, key=lambda x: x["pkg"]):
    p = o["pkg"]; r = inv[p]
    has_src = os.path.isdir(os.path.join(R, "jadx_src", p))
    cs = comp.get(p, [])
    xi = sorted({f[4].split(".")[-1] for f in cs if XI.search(f[4])})[:6]
    exp = sum(1 for f in cs if len(f) > 5 and f[5] == "true" and f[3] in ("service", "receiver", "provider", "activity"))
    rows.append((p, has_src, r["part"] + r["path"], int(r["size"] or 0), o["plat"] if o["plat"] else "-", r["sharedUserId"] or "-", r["internet"] == "1", r["n_perms"], exp, r["boot_receiver"], r["persistent"], xi))
    print(f"{p}\n    src={'Y' if has_src else 'n'} size={int(r['size'] or 0)//1024}KB cert={(o['plat'] or '-')[:8]} uid={r['sharedUserId'] or '-'} net={'Y' if r['internet']=='1' else 'n'} perms={r['n_perms']} exported={exp} boot={r['boot_receiver']} persistent={r['persistent']}")
    print(f"    {r['part']}{r['path']}")
    if xi: print("    xiaomi-ish components:", xi)
    print("    last verdict:", o["src"], o["verdict"])
json.dump([list(x) for x in rows], open(os.path.join(R, "analysis", "unsure_22.json"), "w"), ensure_ascii=False)
