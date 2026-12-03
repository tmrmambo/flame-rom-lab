import os, re, json, csv, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
bypath = {}
for r in csv.reader(open(os.path.join(R, "certs_out", "apk_certs.tsv"), encoding="utf-8", errors="replace"), delimiter="\t"):
    if len(r) > 3: bypath[r[0].replace("\\", "/").lstrip("/")] = r[3][:12]
def cert(pkg):
    r = inv.get(pkg)
    if not r: return "?"
    tail = r["part"] + "/" + r["path"].lstrip("/")
    for k, v in bypath.items():
        if k.endswith(tail): return v
    return "?"
man = {}
for line in open(os.path.join(R, "bundle", "meta", "manifests.jsonl"), encoding="utf-8", errors="replace"):
    try: d = json.loads(line)
    except Exception: continue
    if d.get("package") and d["package"] not in man: man[d["package"]] = d
definer = {}
for p, d in man.items():
    for x in d.get("defined_perms") or []:
        n = x if isinstance(x, str) else x.get("name")
        definer.setdefault(n, []).append(p)
me = "com.android.htmlviewer"; mc = cert(me)
print(me, "cert", mc, "| requests", len(man[me].get("perms") or []), "permissions")
rows = collections.defaultdict(list)
for pm in man[me].get("perms") or []:
    if pm.startswith(("android.permission.", "android.hardware.")): continue
    ds = definer.get(pm)
    if not ds: rows["definer not in this image (framework / apex / unknown)"].append(pm); continue
    for d in ds:
        c = cert(d)
        key = "SAME cert as htmlviewer (grant would be lost after re-sign)" if c == mc else ("platform-signed definer" if c == "c9009d01ebf9" else f"other cert {c}")
        rows[key + f" [{d}]"].append(pm)
for k, v in sorted(rows.items()): print("\n##", k, len(v)); [print("   ", x) for x in v[:12]]
