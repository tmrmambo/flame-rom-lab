import csv, json, os, re, collections, sys
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
inv = [r for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")) if r["package"]]
cert = {r["apk"]: (r.get("sha256") or "")[:8] for r in csv.DictReader(open(os.path.join(R, "certs_out", "apk_certs.tsv"), encoding="utf-8"), delimiter="\t")}
PLAT = "c9009d01"
# --- verdict sources, later = stronger
ORDER = ["plan", "round1", "A1","A2","A3","A4","A5","B","D","E","F","J1","J2","J3","J4","J5","J6","J7","SA","SB","SC1","SC2","SD","SE1","SE2","U1","U2","U3","U4"]
PLAN = {}
for r in csv.DictReader(open(os.path.join(R, "analysis", "PLAN_SIGNING.csv"), encoding="utf-8")):
    PLAN[r["target"]] = r["action"]
led = collections.defaultdict(dict)   # pkg -> {src: verdict}
bad = collections.Counter()
def load(path, tag):
    if not os.path.exists(path): return
    try:
        rows = list(csv.DictReader(open(path, encoding="utf-8", errors="replace")))
    except Exception:
        bad[tag] += 1; return
    for r in rows:
        t = (r.get("target") or "").strip()
        v = (r.get("verdict") or "").strip()
        if not t or not v: continue
        if v not in ("DELETE-OK","DELETE-GUARDED","NEUTRALIZE","MUST-MODIFY","KEEP","UNSURE","REMOVE","PATCH","STUB","DISABLE","HOLD"):
            bad[tag] += 1; continue
        m = re.match(r"([A-Za-z0-9_.\-]+)", t)
        key = m.group(1) if m else t
        led[key][tag] = v
load(os.path.join(R, "analysis", "ledger_merged.csv"), "round1")
for d in ORDER[2:]:
    load(os.path.join(R, "reports", d, "ledger.csv"), d)
print("rows with unreadable verdict/quoting (by source):", dict(bad))

# --- classification
def final(pkg):
    src = led.get(pkg, {})
    best = None
    for tag in reversed(ORDER):
        if tag in src: best = (tag, src[tag]); break
    if best is None and pkg in PLAN: best = ("plan", PLAN[pkg])
    return best

def cls(pkg, internet):
    f = final(pkg)
    if f is None: return ("0 not judged", "-", "-")
    tag, v = f
    if v in ("DELETE-OK",): return ("1 delete (clean)", tag, v)
    if v in ("DELETE-GUARDED","REMOVE"): return ("2 delete (has guarded callers)", tag, v)
    if v in ("NEUTRALIZE","PATCH","STUB","DISABLE","MUST-MODIFY"): return ("3 keep+modify/neutralize", tag, v)
    if v == "KEEP": return ("4 keep as is", tag, v)
    return ("5 unsure", tag, v)

def vendor(p):
    if re.match(r"(com\.qualcomm|com\.qti|vendor\.qti|org\.codeaurora|com\.quicinc|qti\.)", p): return "Qualcomm"
    if re.match(r"(com\.google|com\.android\.vending|com\.android\.chrome)", p): return "Google"
    return "other"
tab = collections.defaultdict(list)
for r in inv:
    p = r["package"]
    if vendor(p) in ("Google","Qualcomm"): continue
    net = r["internet"] == "1"
    c, tag, v = cls(p, net)
    tab[(net, c)].append((p, r["sharedUserId"], cert.get(r["part"] + r["path"], "") == PLAT, tag, v))
tot = collections.Counter()
for (net, c), lst in sorted(tab.items(), key=lambda x: (not x[0][0], x[0][1])):
    print(f"{'NET ' if net else 'noNet'}  {c:34s} {len(lst):4d}   (platform-signed {sum(1 for x in lst if x[2])})")
    tot[net] += len(lst)
print("networked (non-Google/Qualcomm):", tot[True], "| non-networked:", tot[False])
print()
for c in ["0 not judged", "5 unsure"]:
    for p, uid, plat, tag, v in sorted(tab.get((True, c), [])):
        print(f"  [{c}] {p:50s} {'PLAT' if plat else '    '} uid={uid or '-':20s} {tag}:{v}")
json.dump({f"{n}|{c}": [x[0] for x in l] for (n, c), l in tab.items()}, open(os.path.join(R, "analysis", "all_apps_class.json"), "w"), indent=0)
