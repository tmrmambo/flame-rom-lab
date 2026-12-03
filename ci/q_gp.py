import os, csv, re, glob, json
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
for f in sorted(glob.glob(os.path.join(R, "reports", "*", "ledger.csv"))) + [os.path.join(R, "analysis", "ledger_merged.csv")]:
    try:
        for r in csv.DictReader(open(f, encoding="utf-8", errors="replace")):
            t = r.get("target") or ""
            if "guardprovider" in t.lower():
                print("[", os.path.relpath(f, R), "]", r.get("verdict"), "|", t[:70])
                print("    ", re.sub(r"\s+", " ", r.get("notes") or "")[:520])
    except Exception: pass
print("\nZ report dirs:")
for z in ("Z1", "Z2", "Z3"):
    d = os.path.join(R, "reports", z)
    print(z, [(x, os.path.getsize(os.path.join(d, x))) for x in sorted(os.listdir(d)) if x in ("report.md", "ledger.csv")])
