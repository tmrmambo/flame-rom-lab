import csv, os, re, collections, json
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
cert = {r["apk"]: (r.get("sha256") or "")[:8] for r in csv.DictReader(open(os.path.join(R, "certs_out", "apk_certs.tsv"), encoding="utf-8"), delimiter="\t")}
PLAT = "c9009d01"
ORDER = ["A1","A2","A3","A4","A5","B","D","E","F","J1","J2","J3","J4","J5","J6","J7","SA","SB","SC1","SC2","SD","SE1","SE2","U1","U2","U3","U4","V1","V2","V3","V4","V5","V6","V7","V8","W1"]
PLAN = {r["target"]: r["action"] for r in csv.DictReader(open(os.path.join(R, "analysis", "PLAN_SIGNING.csv"), encoding="utf-8"))}
VALID = {"DELETE-OK","DELETE-GUARDED","NEUTRALIZE","MUST-MODIFY","KEEP","UNSURE","REMOVE","PATCH","STUB","DISABLE","HOLD"}
rows = collections.defaultdict(lambda: collections.defaultdict(list))   # pkg -> src -> [(is_pkg_row, verdict, target)]
def load(path, tag):
    if not os.path.exists(path): return
    try: rs = list(csv.DictReader(open(path, encoding="utf-8", errors="replace")))
    except Exception: return
    for r in rs:
        t = (r.get("target") or "").strip(); v = (r.get("verdict") or "").strip()
        if not t or v not in VALID: continue
        m = re.match(r"([A-Za-z0-9_.\-]+)", t); key = m.group(1) if m else t
        is_pkg = (t == key) or bool(re.match(re.escape(key) + r"\s*\((package|[\w. /\-]*\.apk)", t)) or bool(re.match(re.escape(key) + r"\s*$", t))
        rows[key][tag].append((is_pkg, v, t))
load(os.path.join(R, "analysis", "ledger_merged.csv"), "round1")
for d in ORDER: load(os.path.join(R, "reports", d, "ledger.csv"), d)
NEUT = {"NEUTRALIZE","PATCH","STUB","DISABLE","MUST-MODIFY"}
def pkg_verdict(pkg):
    src = rows.get(pkg, {})
    for tag in reversed(["round1"] + ORDER):
        if tag in src:
            lst = src[tag]; pk = [v for ip, v, t in lst if ip]
            if pk:
                for v in pk:
                    if v.startswith(("DELETE", "REMOVE")): return tag, v
                return tag, pk[0]
            vs = [v for _, v, _ in lst]
            if any(v in NEUT for v in vs): return tag, "NEUTRALIZE"
            return tag, vs[0]
    if pkg in PLAN: return "plan", PLAN[pkg]
    return None, None
def needs_apk_patch(pkg):
    n = 0
    for tag in ("U1","U3","U4","V1","V3","V4","V5","V6","V7","W1","SE1","SE2","SD","SB","SC1","A3","A4"):
        for ip, v, t in rows.get(pkg, {}).get(tag, []):
            if v == "MUST-MODIFY" and not ip: n += 1
    return n
# ---- owner decisions (binding) override everything
OWNER = {
 "com.xiaomi.bluetooth": ("DELETE", "owner 2026-11-30"),
 "com.miui.securitycore": ("SILENCE-PATCH", "owner: keep + silence (V6)"),
 "com.miui.securitycenter": ("SILENCE-PATCH", "owner: keep + silence (V7)"),
 "com.longcheertel.AutoTest": ("KEEP", "owner: factory tools kept"), "com.longcheertel.cit": ("KEEP", "owner: factory tools kept"),
 "com.goodix.gftest": ("KEEP", "owner: factory tools kept"), "com.fingerprints.sensortesttool": ("KEEP", "owner: factory tools kept"),
 "com.silead.factorytest": ("KEEP", "owner: factory tools kept"), "com.bsp.logmanager": ("KEEP", "owner: factory tools kept"),
 "com.android.egg": ("KEEP", "owner: factory tools kept"), "android.autoinstalls.config.Xiaomi.model": ("KEEP", "owner: factory tools kept"),
}
CONFIRMED = set(OWNER)
def vendor(p):
    if re.match(r"(com\.qualcomm|com\.qti|vendor\.qti|org\.codeaurora|com\.quicinc|qti\.)", p): return "Qualcomm"
    if re.match(r"(com\.google|com\.android\.vending|com\.android\.chrome)", p): return "Google"
    return "ours"
out = []
for pkg, r in sorted(inv.items()):
    if vendor(pkg) != "ours": continue
    key = r["part"] + r["path"]
    plat = cert.get(key) == PLAT
    net = r["internet"] == "1"
    if pkg in OWNER:
        act, why = OWNER[pkg]; src = "owner"; v = ""
    else:
        src, v = pkg_verdict(pkg)
        n = needs_apk_patch(pkg)
        if v is None: act, why = "UNJUDGED", "no ledger row"
        elif v in ("DELETE-OK",): act, why = "DELETE", "clean"
        elif v in ("DELETE-GUARDED", "REMOVE"): act, why = "DELETE", "guarded callers"
        elif v in NEUT: act, why = ("SILENCE-PATCH" if n else "SILENCE-OVERRIDE"), (f"{n} patch rows" if n else "component-override / hosts / props")
        elif v == "KEEP": act, why = "KEEP", ""
        else: act, why = "UNSURE", ""
    out.append(dict(pkg=pkg, part=r["part"], path=r["path"], net="Y" if net else "", plat="PLATFORM" if plat else cert.get(key, ""), uid=r["sharedUserId"], action=act, why=why, src=src or "", verdict=v or "", owner="YES" if pkg in CONFIRMED else ""))
w = csv.DictWriter(open(r"C:\Users\mujica\Pictures\flame\action_list.csv", "w", newline="", encoding="utf-8-sig"), fieldnames=list(out[0].keys()))
w.writeheader(); w.writerows(sorted(out, key=lambda x: (x["action"], not x["net"], x["pkg"])))
json.dump(out, open(os.path.join(R, "analysis", "action_list.json"), "w"), ensure_ascii=False)
print("ours total:", len(out))
c = collections.Counter((o["net"] == "Y", o["action"]) for o in out)
for net in (True, False):
    print("\nNETWORKED" if net else "\nNO INTERNET PERM")
    for (n, a), k in sorted(c.items(), key=lambda x: x[0][1]):
        if n == net: print(f"   {a:18s} {k}")
print("\n== networked SILENCE-PATCH (modify the APK)")
for o in out:
    if o["net"] and o["action"] == "SILENCE-PATCH": print(f"   {o['pkg']:44s} {'PLAT' if o['plat']=='PLATFORM' else o['plat']:8s} uid={o['uid'] or '-':22s} {o['why']}")
print("\n== networked SILENCE-OVERRIDE (no APK edit)")
for o in out:
    if o["net"] and o["action"] == "SILENCE-OVERRIDE": print(f"   {o['pkg']:44s} {'PLAT' if o['plat']=='PLATFORM' else o['plat']:8s} uid={o['uid'] or '-':22s}")
print("\n== networked UNSURE / UNJUDGED")
for o in out:
    if o["net"] and o["action"] in ("UNSURE", "UNJUDGED"): print(f"   {o['pkg']:44s} {o['action']:9s} {o['src']}:{o['verdict']}")
print("\n== networked KEEP (as is)")
print("   " + ", ".join(o["pkg"] for o in out if o["net"] and o["action"] == "KEEP"))
