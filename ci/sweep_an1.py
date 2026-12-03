import csv, os, re, json, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"; S = os.path.join(R, "sweep_out"); M = os.path.join(R, "bundle", "meta")
act = {o["pkg"]: o["action"] for o in json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))}
inv_by_path = {}
for r in csv.DictReader(open(os.path.join(M, "inventory.csv"), encoding="utf-8")):
    inv_by_path[(r["part"] + r["path"]).lstrip("/")] = r["package"]
def pkg_of(rel):
    return inv_by_path.get(rel)
hits = []
with open(os.path.join(S, "sweep_hits.tsv"), encoding="utf-8", errors="replace") as f:
    rd = csv.reader(f, delimiter="\t"); next(rd)
    for r in rd:
        if len(r) >= 5: hits.append(r)
print("total hits", len(hits))
bycat = collections.Counter(r[2] for r in hits); print("by category:", dict(bycat))
files_by_cat = collections.defaultdict(lambda: collections.defaultdict(set))
for p, mem, cat, kw, cnt, *ctx in hits: files_by_cat[cat][p].add(kw)
def lab(p):
    pk = pkg_of(p)
    if pk: return f"{pk} [{act.get(pk, 'google/qti/other')}]"
    return p
for cat in ("ANTIFRAUD_ZH", "ANTIFRAUD_EN", "REALNAME_ZH", "SECURITY_ZH", "GOV", "CARRIER_CN", "UPLOAD_PII"):
    d = files_by_cat.get(cat, {})
    print(f"\n######## {cat}: {len(d)} files")
    rows = sorted(d.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    for p, kws in rows[:40]:
        if any(p.startswith(x) for x in ("product/app/", "product/priv-app/", "system/system/", "system_ext/", "mi_ext/", "vendor/", "odm/", "product/")):
            print("  ", lab(p)[:70].ljust(70), sorted(kws)[:6])
# REMOTE_LEVER and CN_SDK: only native / non-apk (apks are covered by earlier work)
for cat in ("REMOTE_LEVER", "CN_SDK"):
    d = files_by_cat.get(cat, {}); non_apk = {p: k for p, k in d.items() if not p.endswith((".apk", ".jar"))}
    print(f"\n######## {cat}: {len(d)} files, of which NOT apk/jar: {len(non_apk)}")
    for p, kws in sorted(non_apk.items(), key=lambda kv: -len(kv[1]))[:30]: print("  ", p[:90].ljust(90), sorted(kws)[:5])
# which Chinese-language hits are in text/config files (xml/json/prop/rc)
print("\n######## zh hits in config/text files")
n = 0
for p, mem, cat, kw, cnt, *ctx in hits:
    if cat.endswith("_ZH") and p.lower().endswith((".xml", ".json", ".prop", ".rc", ".conf", ".txt", ".csv", ".cfg")):
        print("  ", p[:80], kw, "x" + cnt, "|", (ctx[0] if ctx else "")[:90]); n += 1
        if n > 30: break
open(os.path.join(R, "reports", "sweep_summary1.txt"), "w").write("done")
