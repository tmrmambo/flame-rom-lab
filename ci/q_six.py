import os, csv, re
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
def rows(lab):
    p = os.path.join(R, "reports", lab, "ledger.csv")
    try: return list(csv.DictReader(open(p, encoding="utf-8", errors="replace")))
    except Exception as e: return []
def clean(s, n): return re.sub(r"\s+", " ", s or "").strip()[:n]
PK = {"V1": "camera", "V3": "misettings", "V4": "miui.core", "U4": "miui.home", "X1": "xiaomi.phone", "X2": "thememanager"}
for lab, nm in PK.items():
    rs = rows(lab)
    print(f"\n######## {lab} {nm}: {len(rs)} rows")
    for r in rs:
        v = (r.get("verdict") or "").strip(); t = r.get("target") or ""
        if v in ("MUST-MODIFY", "NEUTRALIZE", "DELETE-OK", "DELETE-GUARDED"):
            if lab == "U4" and "home" not in t.lower() and "Finder" not in t and "Privacy" not in t: continue
            if lab == "X1" and "phone" not in t.lower() and "j1" not in t and "p029" not in t: continue
            print(f"[{v}] {clean(t, 80)}\n      {clean(r.get('notes'), 330)}")
