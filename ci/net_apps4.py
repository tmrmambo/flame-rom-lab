import json, os, csv, collections
R = r"C:\Users\mujica\flame-lab"
out = json.load(open(os.path.join(R, "analysis", "net_apps_class.json"), encoding="utf-8"))
B = [o for o in out if o["cls"].startswith("B-")]
cert = {}
for r in csv.DictReader(open(os.path.join(R, "certs_out", "apk_certs.tsv"), encoding="utf-8"), delimiter="\t"):
    cert[r["apk"]] = (r.get("sha256") or "")[:8], (r.get("dn") or "")[:60]
print("count", len(B))
for o in sorted(B, key=lambda o: o["pkg"]):
    s, dn = cert.get(o["part"] + o["path"], ("", ""))
    print(f'{o["pkg"]:36s} plat={"Y" if o["plat"] else "n"} sig={s or "-":8s} uid={o["uid"] or "-":22s} {dn}')
# what do the ledgers say about HOW to neutralize them? (notes of rows whose target starts with the pkg)
import re
want = {o["pkg"] for o in B}
rows = []
for f in ["SB", "SC1", "SD", "SE1", "SE2", "SA"]:
    p = os.path.join(R, "reports", f, "ledger.csv")
    try:
        for r in csv.DictReader(open(p, encoding="utf-8")):
            t = (r.get("target") or "")
            for w in want:
                if t.startswith(w):
                    rows.append((w, f, r.get("verdict", ""), (r.get("notes") or "")[:230]))
    except Exception as e:
        print("err", p, e)
print()
for w, f, v, n in sorted(rows):
    print(f"[{w}] {f} {v}: {n}")
