import os, re, json, csv, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
PK = ["com.android.camera", "com.android.thememanager", "com.miui.core", "com.miui.home", "com.miui.securitycenter", "com.miui.securitycore", "com.xiaomi.misettings", "com.xiaomi.phone", "miui.systemui.plugin"]
rows = list(csv.reader(open(os.path.join(R, "certs_out", "apk_certs.tsv"), encoding="utf-8", errors="replace"), delimiter="\t"))
print("sample apk values:", [r[0] for r in rows[1:4]])
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
bypath = {}
for r in rows[1:]:
    bypath[r[0].replace("\\", "/").lstrip("/")] = r[3][:12]
def cert_of(pkg):
    r = inv.get(pkg)
    if not r: return None
    tail = r["path"].lstrip("/")
    for k, v in bypath.items():
        if k.endswith(r["part"] + "/" + tail) or k.endswith(tail) and r["part"] in k: return v
    base = tail.split("/")[-1]
    c = [v for k, v in bypath.items() if k.endswith("/" + base)]
    return c[0] if len(c) == 1 else None
cert = {p: cert_of(p) for p in inv}
print("packages with a cert resolved:", sum(1 for v in cert.values() if v), "of", len(inv))
PLAT = "c9009d01ebf9"
act = {o["pkg"]: o["action"] for o in json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))}
man = {}
for line in open(os.path.join(R, "bundle", "meta", "manifests.jsonl"), encoding="utf-8", errors="replace"):
    try: d = json.loads(line)
    except Exception: continue
    if d.get("package") and d["package"] not in man: man[d["package"]] = d
for pk in PK:
    d = man.get(pk, {}); own = cert.get(pk)
    names = [x if isinstance(x, str) else x.get("name") for x in (d.get("defined_perms") or [])]
    tag = "PLATFORM" if own == PLAT else ("NOT platform" if own else "cert unresolved")
    print(f"\n### {pk}  cert={own} ({tag})  defines {len(names)} permissions")
    if not names: continue
    req = collections.defaultdict(list)
    for q, m in man.items():
        if q == pk or act.get(q) == "DELETE": continue
        for pm in m.get("perms") or []:
            if pm in names: req[q].append(pm)
    print("   kept requesters:", len(req), "| by cert:", dict(collections.Counter((cert.get(q) or "?") for q in req)))
    if own and own != PLAT:
        risky = sorted(q for q in req if cert.get(q) == own)
        print("   SAME-cert requesters that would lose the grant after re-signing:", len(risky), risky[:12])
