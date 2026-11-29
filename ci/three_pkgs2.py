import csv, json, os, re, collections
R = r"C:\Users\mujica\flame-lab"
pk = ["com.android.printspooler", "com.miui.calculator", "com.xiaomi.bluetooth"]
print("== ledger rows (all rounds) whose target starts with the package")
srcs = [("round1", os.path.join(R, "analysis", "ledger_merged.csv"))] + [(d, os.path.join(R, "reports", d, "ledger.csv")) for d in ["SA", "SB", "SC1", "SC2", "SD", "SE1", "SE2", "J4", "J6", "J7"]]
for tag, p in srcs:
    if not os.path.exists(p): continue
    try:
        for r in csv.DictReader(open(p, encoding="utf-8")):
            t = (r.get("target") or "")
            for w in pk:
                if t.startswith(w):
                    print(f"[{tag}] {r.get('verdict')} | {t[:70]} | dep: {(r.get('depended_by') or '')[:200]} | {(r.get('notes') or '')[:300]} | ev: {(r.get('evidence') or '')[:300]}")
    except Exception as e:
        print("err", p, e)
print()
print("== replacement apps present in the firmware (any partition)")
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if re.search(r"calculator|printservice|print\b|bluetooth", r["package"], re.I) or re.search(r"[Cc]alc|Print", r["path"]):
        print("  ", r["package"], r["part"], r["path"], "uid=", r["sharedUserId"])
print()
print("== other APKs signed with the same certs as the three")
cert = {}
for r in csv.DictReader(open(os.path.join(R, "certs_out", "apk_certs.tsv"), encoding="utf-8"), delimiter="\t"):
    cert[r["apk"]] = (r.get("sha256") or "")[:8]
c = collections.Counter(cert.values())
for tag in ["d45f076f", "9ce631cb"]:
    print(tag, "signs", c.get(tag), "APKs")
    print("   ", [k.split("/")[-1] for k, v in cert.items() if v == tag][:70])
print()
print("== bluetooth-uid packages")
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["sharedUserId"] == "android.uid.bluetooth":
        print("  ", r["package"], r["part"], r["path"], "sig", cert.get(r["part"] + r["path"], ""))
