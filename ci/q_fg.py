import os, csv, json, glob, re, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
P = "com.miui.android.fashiongallery"
print("jadx_src exists:", os.path.isdir(os.path.join(R, "jadx_src", P)))
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] == P:
        print({k: r[k] for k in r if k in ("part","path","size","sharedUserId","internet","n_perms","boot_receiver","persistent","cert_sha256")})
        break
# every ledger row mentioning the package
for f in glob.glob(os.path.join(R, "reports", "*", "ledger.csv")) + [os.path.join(R, "analysis", "ledger_merged.csv")]:
    try:
        for r in csv.DictReader(open(f, encoding="utf-8", errors="replace")):
            blob = " ".join((r.get(k) or "") for k in r)
            if P in blob or "fashiongallery" in blob.lower():
                print("\n[", os.path.relpath(f, R), "]", r.get("verdict"), "|", r.get("target"), "\n   ", re.sub(r"\s+", " ", (r.get("notes") or ""))[:500], "\n   EV:", re.sub(r"\s+", " ", (r.get("evidence") or ""))[:200])
    except Exception as e:
        pass
# who references it in the kept system code
ref = os.path.join(R, "analysis", "removal_refs.json")
if os.path.exists(ref):
    d = json.load(open(ref, encoding="utf-8"))
    for k in (d if isinstance(d, dict) else []):
        if "fashiongallery" in k:
            print("\nremoval_refs:", k, json.dumps(d[k], ensure_ascii=False)[:1500])
