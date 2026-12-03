import json, os, csv, glob, collections, re
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
act = json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))
# all ledger rows, newest rounds last
order = ["analysis/ledger_merged.csv"] + [f"reports/{x}/ledger.csv" for x in
  ["J1","J2","J3","J4","J5","J6","J7","SA","SB","SC1","SC2","SD","SE1","SE2","U1","U2","U3","U4","V1","V2","V3","V4","V5","V6","V7","V8","V9","V10","V11","V12","V13","W1","X1","X2","X3"]]
rows = collections.defaultdict(list)
for f in order:
    p = os.path.join(R, f)
    if not os.path.exists(p): continue
    try:
        for r in csv.DictReader(open(p, encoding="utf-8", errors="replace")):
            t = (r.get("target") or "").strip()
            if t: rows[t].append((f.split("/")[1] if f.startswith("reports") else "R1", r))
    except Exception: pass
def pkgrows(pkg):
    out = []
    for t, lst in rows.items():
        if t == pkg or t.startswith(pkg + " ") or t.startswith(pkg + "/") or t.startswith(pkg + "::") or t.startswith(pkg + ":"):
            out += lst
    return out
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
def clean(s, n): return re.sub(r"\s+", " ", (s or "")).strip()[:n]
out = []
for o in sorted(act, key=lambda x: x["pkg"]):
    pr = pkgrows(o["pkg"])
    # prefer package-level row from the newest round
    best = None
    for src, r in pr:
        if (r.get("target") or "").strip() == o["pkg"]: best = (src, r)
    if best is None and pr: best = pr[-1]
    notes = clean(best[1].get("notes"), 330) if best else ""
    ev = clean(best[1].get("evidence"), 120) if best else ""
    v = (best[1].get("verdict") if best else "") or ""
    nrows = len(pr)
    out.append(dict(pkg=o["pkg"], action=o["action"], loc=(inv.get(o["pkg"], {}).get("part", "") + inv.get(o["pkg"], {}).get("path", "")),
                    net=o["net"], uid=o["uid"] or "", plat="PLATFORM" if o["plat"] == "PLATFORM" else (o["plat"] or "")[:8],
                    rounds=best[0] if best else "", last_verdict=v, notes=notes, evidence=ev, rows=nrows, owner=o.get("owner", "")))
json.dump(out, open(os.path.join(R, "analysis", "full_list.json"), "w", encoding="utf-8"), ensure_ascii=False)
print(collections.Counter(x["action"] for x in out))
print("with no ledger text at all:", sum(1 for x in out if not x["notes"]))
for x in out:
    if x["action"] == "DELETE":
        print(f"{x['pkg']}|{x['loc'].split('/')[-1]}|{x['rounds']}|{x['last_verdict']}|{x['notes'][:260]}")
