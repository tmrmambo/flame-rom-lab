import os, re, csv, json, glob, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"; M = os.path.join(R, "bundle", "meta")
def clean(s, n): return re.sub(r"\s+", " ", s or "").strip()[:n]
PK = {"contacts": "com.android.contacts", "deskclock": "com.android.deskclock", "systemui": "com.android.systemui", "notification": "com.miui.notification", "notes": "com.miui.notes",
      "intentresolver": "com.android.intentresolver", "storagemanager": "com.android.storagemanager", "misound": "com.miui.misound", "daemon": "com.miui.daemon", "misight": "com.miui.misightservice",
      "htmlviewer": "com.android.htmlviewer", "powerkeeper": "com.miui.powerkeeper", "lbe": "com.lbe.security.miui", "phone": "com.android.phone"}
files = sorted(glob.glob(os.path.join(R, "reports", "*", "ledger.csv"))) + [os.path.join(R, "analysis", "ledger_merged.csv")]
rows = collections.defaultdict(list)
for f in files:
    lab = os.path.basename(os.path.dirname(f)) if "reports" in f else "R1"
    try:
        for r in csv.DictReader(open(f, encoding="utf-8", errors="replace")):
            t = r.get("target") or ""
            for k, pk in PK.items():
                if t == pk or t.startswith(pk + " ") or t.startswith(pk + "/") or t.startswith(pk + ":"):
                    rows[k].append((lab, (r.get("verdict") or "").strip(), t, clean(r.get("notes"), 400)))
    except Exception: pass
order = {"Z1": 9, "Z2": 8, "Z3": 9, "Y3": 7, "Y4": 7, "X3": 7, "X1": 7, "V12": 7, "V8": 6}
for k in PK:
    rs = rows[k]
    print(f"\n######## {k} ({PK[k]}): {len(rs)} ledger rows from {sorted({r[0] for r in rs})}")
    seen = 0
    for lab, v, t, n in sorted(rs, key=lambda r: -order.get(r[0], 0)):
        if k in ("misight", "htmlviewer", "daemon", "intentresolver", "storagemanager", "misound", "lbe", "powerkeeper") or seen < 3:
            print(f"  [{lab}] {v:15s} {t[:90]}\n        {n}")
        seen += 1
        if seen >= (7 if k in ("misight", "htmlviewer", "daemon", "intentresolver", "storagemanager", "misound", "lbe", "powerkeeper") else 4): break
