import csv, os, re, json, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"; S = os.path.join(R, "sweep_out"); M = os.path.join(R, "bundle", "meta")
# ---- 1. zip-like files in the image that the inventory (apk) / jar_endpoints (jar) do not know
known = set()
for r in csv.DictReader(open(os.path.join(M, "inventory.csv"), encoding="utf-8")): known.add((r["part"] + r["path"]).lstrip("/"))
for line in open(os.path.join(M, "jar_endpoints.jsonl"), encoding="utf-8"):
    d = json.loads(line); known.add((d["part"] + d["path"]).lstrip("/"))
unk = []; ext = collections.Counter()
for l in open(os.path.join(S, "ziplike.tsv"), encoding="utf-8"):
    f = l.rstrip("\n").split("\t")
    if f[0] not in known:
        unk.append(f); ext[os.path.splitext(f[0])[1].lower() or "(none)"] += 1
print("zip/dex files not in inventory/jar list:", len(unk), dict(ext))
for f in sorted(unk, key=lambda x: -int(x[1]))[:45]:
    print("  ", f[0][:100].ljust(100), f[1].rjust(10), f[2], "members=" + f[3])
# ---- 2. init services
rows = list(csv.DictReader(open(os.path.join(S, "rc_services.tsv"), encoding="utf-8"), delimiter="\t"))
print("\nrc services:", len(rows))
vend = re.compile(r"xiaomi|miui|/mi_|mi\.|hypsys|misight|millet|mcd|mqsas|joyose|mrmd|dlsc|mtd|tida|fido|otrp|vsimapp|thermal|perf|boost|cloud|report|stat|log|diag|sudebug|shell|su_|rootpub|rotatekey|socid|checkms|micharge|mlipay|hyper|mi_ic|xms|migt", re.I)
base = set()
print("\nservices whose name or executable looks vendor-specific (name | exe | user | class | flags | file):")
n = 0
for r in sorted(rows, key=lambda r: (r["file"], r["name"])):
    if vend.search(r["name"]) or vend.search(r["exe"]):
        print(f"  {r['name'][:34]:34s} {r['exe'][:56]:56s} {r['user'][:10]:10s} {r['class'][:10]:10s} {r['flags'][:22]:22s} {os.path.basename(r['file'])[:34]}"); n += 1
print("count:", n)
open(os.path.join(R, "reports", "sweep_summary2.txt"), "w").write("done")
