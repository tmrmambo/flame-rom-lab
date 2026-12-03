import os, re, json, csv, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
PK = ["com.android.camera", "com.android.thememanager", "com.miui.core", "com.miui.home", "com.miui.securitycenter", "com.miui.securitycore", "com.xiaomi.misettings", "com.xiaomi.phone", "miui.systemui.plugin"]
p = os.path.join(R, "certs_out", "apk_certs.tsv")
rows = list(csv.reader(open(p, encoding="utf-8", errors="replace"), delimiter="\t"))
print("apk_certs.tsv header:", rows[0][:8], "rows", len(rows))
H = rows[0]
def col(*names):
    for n in names:
        for i, h in enumerate(H):
            if n in h.lower(): return i
ci_pkg = col("package", "pkg"); ci_cert = col("sha256", "cert", "digest")
print("pkg col", ci_pkg, H[ci_pkg] if ci_pkg is not None else None, "| cert col", ci_cert, H[ci_cert] if ci_cert is not None else None)
cert = {}
for r in rows[1:]:
    try:
        if r[ci_pkg]: cert[r[ci_pkg]] = r[ci_cert][:12]
    except Exception: pass
PLAT = "c9009d01ebf9"
act = {o["pkg"]: o["action"] for o in json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))}
man = {}
for line in open(os.path.join(R, "bundle", "meta", "manifests.jsonl"), encoding="utf-8", errors="replace"):
    try: d = json.loads(line)
    except Exception: continue
    if d.get("package") and d["package"] not in man: man[d["package"]] = d
print("\npackage / own cert / permissions it DEFINES / requesters outside itself (kept ones only) and their certs")
for pk in PK:
    d = man.get(pk, {}); own = cert.get(pk, "?")
    dp = d.get("defined_perms") or []
    names = [x if isinstance(x, str) else x.get("name") for x in dp]
    print(f"\n### {pk}  cert={own}  {'(PLATFORM)' if own == PLAT else '(NOT platform)'}  defines {len(names)} permissions")
    if not names: continue
    req = collections.defaultdict(list)
    for q, m in man.items():
        if q == pk: continue
        if act.get(q) == "DELETE": continue
        for pm in m.get("perms") or []:
            if pm in names: req[q].append(pm)
    byc = collections.Counter(cert.get(q, "?") for q in req)
    print("   requesters kept:", len(req), "| by cert:", dict(byc))
    if own != PLAT:
        risky = [q for q in req if cert.get(q, "?") == own]
        print("   SAME-CERT requesters (would lose signature grant after re-sign):", len(risky), risky[:15])
        other = [q for q in req if cert.get(q, "?") not in (own, PLAT)]
        print("   other-cert requesters:", other[:10])
    else:
        nonplat = [q for q in req if cert.get(q, "?") != PLAT]
        print("   non-platform requesters (never had the grant by signature unless their cert == definer):", nonplat[:10])
