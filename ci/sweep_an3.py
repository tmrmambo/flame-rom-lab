import csv, os, re, json, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"; S = os.path.join(R, "sweep_out"); FL = os.path.join(R, "bundle", "filelists")
# ---- all paths of the image (filelists), by absolute path as init sees it
allp = {}
for fn in os.listdir(FL):
    part = fn[:-4]
    for l in open(os.path.join(FL, fn), encoding="utf-8", errors="replace"):
        f = l.rstrip("\n").split("\t")
        if len(f) >= 9: allp[(part + f[0]).replace("system/system/", "system/", 1) if part == "system" else part + f[0]] = (f[1], f[8], f[6])
def exists(exe):
    e = exe.lstrip("/")
    for cand in (e, e.replace("system/", "system/system/", 1) if e.startswith("system/") else e):
        if cand in allp: return allp[cand]
    if e.startswith("system/vendor/"): return exists("/" + e.replace("system/vendor/", "vendor/", 1))
    return None
rows = list(csv.DictReader(open(os.path.join(S, "rc_services.tsv"), encoding="utf-8"), delimiter="\t"))
dead = []; seen = set()
for r in rows:
    exe = r["exe"]
    if not exe.startswith("/") or r["name"] in seen: continue
    seen.add(r["name"])
    if exe in ("/system/bin/sh",): continue
    if exists(exe) is None: dead.append((r["name"], exe, r["user"], r["class"], r["flags"], os.path.basename(r["file"])))
print("services:", len(rows), "| rc stanzas whose executable is NOT in the image:", len(dead))
for d in sorted(dead, key=lambda x: x[5]): print("   ", " | ".join(x[:44] for x in d))
# ---- native hits
hits = []
with open(os.path.join(S, "sweep_hits.tsv"), encoding="utf-8", errors="replace") as f:
    rd = csv.reader(f, delimiter="\t"); next(rd)
    for r in rd:
        if len(r) >= 5: hits.append(r)
elfs = {l.split("\t")[0] for l in open(os.path.join(S, "elf_list.tsv"), encoding="utf-8")}
nat = collections.defaultdict(lambda: collections.defaultdict(set))
for p, mem, cat, kw, cnt, *ctx in hits:
    if p in elfs and not p.startswith(("system/system/lib", "vendor/lib", "system_dlkm", "vendor_dlkm", "system_ext/lib")) or (p in elfs and "/bin/" in p):
        nat[p][cat].add(kw)
BORING = {"REMOTE_LEVER": {"device_lock", "devicelock", "simlock", "remote_lock"}}
print("\nnative EXECUTABLES (bin dirs) with hits (category -> keywords):")
n = 0
for p, d in sorted(nat.items()):
    if "/bin/" not in p and "/xbin/" not in p: continue
    d2 = {c: sorted(k for k in ks if k not in BORING.get(c, set())) for c, ks in d.items()}
    d2 = {c: k for c, k in d2.items() if k}
    if d2: print("  ", p.ljust(66), d2); n += 1
print("count:", n)
# ---- native libraries / other ELF with zh-language or anti-fraud / gov hits
print("\nnative libs and other ELF with zh / antifraud / gov / upload hits:")
for p, d in sorted(nat.items()):
    if "/bin/" in p or "/xbin/" in p: continue
    c = {k: sorted(v)[:4] for k, v in d.items() if k in ("ANTIFRAUD_ZH", "ANTIFRAUD_EN", "REALNAME_ZH", "SECURITY_ZH", "GOV", "UPLOAD_PII")}
    if c: print("  ", p.ljust(66), c)
# ---- executables in bin dirs, vendor-named, by partition (who is root, who has network libs)
print("\nExecutables in */bin that the earlier inventory work never classified (names containing xiaomi|miui|mi_|mtk|xms|hyper):")
for p in sorted(elfs):
    if ("/bin/" in p or "/xbin/" in p) and re.search(r"xiaomi|miui|/mi_|/mi[A-Z]|hyper|xms|mimd|migt|mqs|millet|mtb|cit_|cnss|zram", p, re.I): print("  ", p)
