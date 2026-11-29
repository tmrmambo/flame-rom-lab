import csv, os, re, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
cert = {}
for r in csv.DictReader(open(os.path.join(R, "certs_out", "apk_certs.tsv"), encoding="utf-8"), delimiter="\t"):
    cert[r["apk"]] = (r.get("sha256") or "")
print("== certs_out files:", os.listdir(os.path.join(R, "certs_out")))
print("\n== members of android.uid.bluetooth (system image + apex)")
for base, meta in (("bundle", ["bundle", "meta", "inventory.csv"]), ("bundle_apex", ["bundle_apex", "meta", "inventory.csv"])):
    for r in csv.DictReader(open(os.path.join(R, *meta), encoding="utf-8")):
        if r["sharedUserId"] == "android.uid.bluetooth":
            key = r["part"] + r["path"]
            print(f"  [{base}] {r['package']:28s} {key[:70]:70s} cert={cert.get(key, '(no cert row)')[:16]}")
print("\n== framework-res (the `android` package) cert")
for k, v in cert.items():
    if k.endswith("framework-res.apk"): print("  ", k, v[:16])
print("\n== any signing info for apex payloads?")
for dp, dn, fn in os.walk(os.path.join(R, "bundle_apex")):
    for f in fn:
        if re.search(r"cert|sign|avb|pubkey|key", f, re.I): print("   ", os.path.join(dp, f)[len(R) + 1:])
print("\n== apex file list for bluetooth")
for dp, dn, fn in os.walk(os.path.join(R, "bundle_apex")):
    if "bt" in dp.lower() and "manifests" in dp:
        for f in fn: print("   ", os.path.join(dp, f)[len(R) + 1:])
pk = ["com.xiaomi.bluetooth", "com.miui.calculator", "com.android.printspooler"]
print("\n== mentions in system-side code")
for lab in ("services", "miui-services", "miui-framework"):
    base = os.path.join(R, "jadx_src", lab, "sources")
    cnt = collections.Counter(); samples = collections.defaultdict(list)
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.endswith(".java"): continue
            p = os.path.join(dp, f)
            try:
                for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
                    for k in pk:
                        if k in l:
                            cnt[k] += 1
                            if len(samples[k]) < 7: samples[k].append(f"{p[len(base) + 1:]}:{i}: {l.strip()[:125]}")
            except OSError: pass
    print(f"-- {lab}: {dict(cnt)}")
    for k, v in samples.items():
        for s in v: print("     ", s)
