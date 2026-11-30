import os, csv, collections, json
R = r"C:\Users\mujica\flame-lab"
D = os.path.join(R, "jadx_src")
expected = {}   # label -> (java_files, source_dir)
for d in ("jadx_out", "jadx_out2", "jadx_out3", "jadx_out4", "jadx_out5", "jadx_out6"):
    p = os.path.join(R, d, "_summary.tsv")
    if not os.path.exists(p): continue
    for r in csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"):
        try: expected[r["label"]] = (int(r["java_files"]), d)
        except Exception: pass
rows = []
for label, (exp, d) in sorted(expected.items()):
    base = os.path.join(D, label)
    n = 0
    for dp, dn, fn in os.walk(base): n += sum(1 for f in fn if f.endswith(".java"))
    rows.append((label, exp, n, d))
bad = [r for r in rows if r[2] < r[1]]
print(f"labels checked: {len(rows)} | incomplete: {len(bad)}")
for label, exp, n, d in sorted(bad, key=lambda x: x[2] / max(1, x[1])):
    print(f"  {label:50s} expected {exp:6d}  have {n:6d}  ({100*n//max(1,exp)}%)  from {d}")
json.dump([r[0] for r in bad], open(os.path.join(R, "analysis", "incomplete_labels.json"), "w"))
