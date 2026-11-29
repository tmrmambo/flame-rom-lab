import csv, os, re, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
inv = [r for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")) if r["package"]]
cert = {r["apk"]: (r.get("sha256") or "")[:8] for r in csv.DictReader(open(os.path.join(R, "certs_out", "apk_certs.tsv"), encoding="utf-8"), delimiter="\t")}
PLAT = "c9009d01"
ORDER = ["A1","A2","A3","A4","A5","B","D","E","F","J1","J2","J3","J4","J5","J6","J7","SA","SB","SC1","SC2","SD","SE1","SE2","U1","U2","U3","U4"]
PLAN = {r["target"]: r["action"] for r in csv.DictReader(open(os.path.join(R, "analysis", "PLAN_SIGNING.csv"), encoding="utf-8"))}
VALID = {"DELETE-OK","DELETE-GUARDED","NEUTRALIZE","MUST-MODIFY","KEEP","UNSURE","REMOVE","PATCH","STUB","DISABLE","HOLD"}
rows_by = collections.defaultdict(lambda: collections.defaultdict(list))   # pkg -> src -> [(exact, verdict)]
def load(path, tag):
    if not os.path.exists(path): return
    try: rows = list(csv.DictReader(open(path, encoding="utf-8", errors="replace")))
    except Exception: return
    for r in rows:
        t = (r.get("target") or "").strip(); v = (r.get("verdict") or "").strip()
        if not t or v not in VALID: continue
        m = re.match(r"([A-Za-z0-9_.\-]+)", t); key = m.group(1) if m else t
        exact = (t == key) or bool(re.match(re.escape(key) + r"\s*\(", t))
        rows_by[key][tag].append((exact, v))
load(os.path.join(R, "analysis", "ledger_merged.csv"), "round1")
for d in ORDER: load(os.path.join(R, "reports", d, "ledger.csv"), d)
NEUT = {"NEUTRALIZE","PATCH","STUB","DISABLE","MUST-MODIFY"}
SEV = ["MUST-MODIFY","NEUTRALIZE","PATCH","STUB","DISABLE","UNSURE","HOLD","DELETE-GUARDED","REMOVE","DELETE-OK","KEEP"]
def decide(lst):
    vs = [v for _, v in lst]; ex = [v for e, v in lst if e]
    if ex and ex[0].startswith(("DELETE", "REMOVE")): return ex[0]
    if any(v in NEUT for v in vs): return "NEUTRALIZE"
    if ex: return ex[0]
    return sorted(vs, key=SEV.index)[0]
def final(pkg):
    src = rows_by.get(pkg, {})
    for tag in reversed(["round1"] + ORDER):
        if tag in src: return (tag, decide(src[tag]))
    if pkg in PLAN: return ("plan", PLAN[pkg])
    return None
def bucket(f):
    if f is None: return "NOT-JUDGED"
    return {"DELETE-OK":"DELETE","DELETE-GUARDED":"DELETE (guarded callers)","REMOVE":"DELETE (guarded callers)","NEUTRALIZE":"KEEP+NEUTRALIZE","PATCH":"KEEP+NEUTRALIZE","STUB":"KEEP+NEUTRALIZE","DISABLE":"KEEP+NEUTRALIZE","MUST-MODIFY":"KEEP+NEUTRALIZE","KEEP":"KEEP"}.get(f[1], "UNSURE")
def vendor(p):
    if re.match(r"(com\.qualcomm|com\.qti|vendor\.qti|org\.codeaurora|com\.quicinc|qti\.)", p): return "Qualcomm"
    if re.match(r"(com\.google|com\.android\.vending|com\.android\.chrome)", p): return "Google"
    return "ours"
out = []
seen = set()
for r in inv:
    p = r["package"]; k = (p, r["part"])
    if k in seen: continue
    seen.add(k)
    f = final(p)
    out.append([p, vendor(p), r["part"], r["path"], "Y" if r["internet"] == "1" else "", "PLATFORM" if cert.get(r["part"]+r["path"]) == PLAT else cert.get(r["part"]+r["path"], ""), r["sharedUserId"], bucket(f), (f[0]+":"+f[1]) if f else ""])
out.sort(key=lambda x: (x[7], x[1], x[0]))
w = csv.writer(open(r"C:\Users\mujica\Pictures\flame\all_apps_status.csv", "w", newline="", encoding="utf-8-sig"))
w.writerow(["package","vendor","partition","path","internet","signer","sharedUid","status","source:verdict"]); w.writerows(out)
c = collections.Counter((x[4] == "Y", x[7]) for x in out if x[1] == "ours")
print("OURS (non-Google, non-Qualcomm):", sum(c.values()))
for net in (True, False):
    print("NETWORKED" if net else "NO INTERNET perm", sum(v for (n, s), v in c.items() if n == net))
    for (n, s), v in sorted(c.items()):
        if n == net: print(f"    {s:28s} {v}")
print("\nGoogle:", sum(1 for x in out if x[1]=="Google"), " Qualcomm:", sum(1 for x in out if x[1]=="Qualcomm"))
for s in ("KEEP+NEUTRALIZE", "UNSURE", "NOT-JUDGED"):
    print(f"\n== networked / {s}")
    for x in out:
        if x[1] == "ours" and x[4] == "Y" and x[7] == s: print("  ", x[0], "PLAT" if x[5] == "PLATFORM" else "", x[6] or "", x[8])
print("\n== checks")
for p in ["com.android.htmlviewer","com.miui.home","com.mi.android.globallauncher","com.xiaomi.account","com.miui.securitycore","com.miui.securityadd","com.android.settings","com.xiaomi.bluetooth","com.miui.calculator","com.android.printspooler"]:
    x = [o for o in out if o[0] == p]
    print("  ", p, x[0][7], x[0][8] if x else "")
