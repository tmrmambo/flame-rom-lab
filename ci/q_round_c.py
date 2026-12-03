import os, re, csv, json, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"; M = os.path.join(R, "bundle", "meta"); J = os.path.join(R, "jadx_src")
out = []
def P(*a):
    s = " ".join(str(x) for x in a); out.append(s); print(s)
inv = {}
for r in csv.DictReader(open(os.path.join(M, "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
bypath = {}
for r in csv.reader(open(os.path.join(R, "certs_out", "apk_certs.tsv"), encoding="utf-8", errors="replace"), delimiter="\t"):
    bypath[r[0].replace("\\", "/").lstrip("/")] = r[3][:12] if len(r) > 3 else ""
def cert(pkg):
    r = inv.get(pkg)
    if not r: return "?"
    tail = r["part"] + "/" + r["path"].lstrip("/")
    for k, v in bypath.items():
        if k.endswith(tail): return v
    c = [v for k, v in bypath.items() if k.endswith("/" + r["path"].split("/")[-1])]
    return c[0] if len(c) == 1 else "?"
act = {o["pkg"]: o["action"] for o in json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))}
man = {}
for line in open(os.path.join(M, "manifests.jsonl"), encoding="utf-8", errors="replace"):
    try: d = json.loads(line)
    except Exception: continue
    if d.get("package") and d["package"] not in man: man[d["package"]] = d
refs = json.load(open(os.path.join(R, "analysis", "removal_refs.json"), encoding="utf-8"))
def refinfo(pk):
    e = refs.get(pk) if isinstance(refs, dict) else None
    if e is None and isinstance(refs, list):
        for x in refs:
            if x.get("target") == pk or x.get("pkg") == pk: e = x
    return e
for pk in ("com.miui.misightservice", "com.miui.daemon", "com.android.htmlviewer"):
    r = inv[pk]; d = man.get(pk, {})
    P(f"\n########## {pk}: {r['part']}{r['path']} uid={r['sharedUserId'] or '-'} cert={cert(pk)} persistent={r['persistent']} boot={r['boot_receiver']} net={r['internet']}")
    names = [x if isinstance(x, str) else x.get("name") for x in (d.get("defined_perms") or [])]
    P("  defines", len(names), "permissions;", names[:6])
    req = collections.defaultdict(list)
    for q, m in man.items():
        if q == pk or act.get(q) == "DELETE": continue
        for pm in m.get("perms") or []:
            if pm in names: req[q].append(pm)
    P("  kept requesters:", len(req), "by cert:", dict(collections.Counter(cert(q) for q in req)))
    nonplat = sorted(q for q in req if cert(q) != "c9009d01ebf9")
    P("  requesters NOT platform-signed:", nonplat[:12])
    e = refinfo(pk)
    if e:
        P("  removal_refs keys:", list(e.keys()))
        P("  code_ref_labels:", (e.get("code_ref_labels") or [])[:25])
        P("  manifest_refs:", (e.get("manifest_refs") or [])[:10])
        P("  tree_refs:", (e.get("tree_refs") or [])[:10])
        P("  perm_users_kept:", (e.get("perm_users_kept") or [])[:10])
        sm = e.get("samples") or {}
        items = list(sm.items())[:6] if isinstance(sm, dict) else list(sm)[:6]
        for s in items: P("   sample:", str(s)[:260])
    else: P("  (no removal_refs entry)")
# system-side string refs
P("\n########## string references to the package names in system_server code and core apps (file:line)")
for pk, key in (("misightservice", "com.miui.misightservice"), ("daemon", "com.miui.daemon")):
    n = 0
    for lab in ("miui-services", "miui-framework", "services", "miui-wifi-service", "com.android.systemui", "com.android.settings", "com.miui.home", "com.miui.securitycenter", "com.android.phone"):
        base = os.path.join(J, lab)
        if not os.path.isdir(base): continue
        for dp, dn, fn in os.walk(base):
            for f in fn:
                if not f.endswith(".java"): continue
                p = os.path.join(dp, f)
                try: L = open(p, encoding="utf-8", errors="replace").read().split("\n")
                except Exception: continue
                for i, l in enumerate(L):
                    if key in l and not l.lstrip().startswith(("import ", "package ")):
                        P(f"  [{pk}] {lab}/{os.path.relpath(p, base).replace(chr(92), '/')}:{i+1}: {l.strip()[:170]}"); n += 1
                        break
                if n >= 40: break
            if n >= 40: break
        if n >= 40: break
open(os.path.join(R, "reports", "round_c.txt"), "w", encoding="utf-8").write("\n".join(out))
