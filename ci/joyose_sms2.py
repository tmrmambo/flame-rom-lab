import csv, os, re, json, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
# 1) permissions Joyose DEFINES
defined = []
for line in open(os.path.join(R, "bundle", "meta", "manifests.jsonl"), encoding="utf-8"):
    try: o = json.loads(line)
    except Exception: continue
    if o.get("package") == "com.xiaomi.joyose":
        defined = o.get("defined_perms") or []
        print("Joyose defines", len(defined), "permissions:")
        for d in defined: print("   ", d if isinstance(d, str) else json.dumps(d, ensure_ascii=False)[:160])
        break
names = set((d if isinstance(d, str) else d.get("name", "")) for d in defined)
# 2) who requests them
print("\n== requesters of Joyose-defined permissions")
req = collections.defaultdict(list)
for line in open(os.path.join(R, "bundle", "meta", "manifests.jsonl"), encoding="utf-8"):
    try: o = json.loads(line)
    except Exception: continue
    for p in (o.get("perms") or []):
        pn = p if isinstance(p, str) else p.get("name", "")
        if pn in names and o.get("package") != "com.xiaomi.joyose":
            req[o.get("package")].append(pn)
for pkg, ps in sorted(req.items()): print("  ", pkg, sorted(set(ps)))
# 3) in the SMS app: what does it do with Joyose-related strings/permissions?
print("\n== com.android.mms / aicr: Joyose mentions in decompiled code")
for lab in ("com.android.mms", "com.android.contacts", "com.android.phone", "com.android.providers.telephony"):
    base = os.path.join(R, "jadx_src", lab, "sources")
    if not os.path.isdir(base): print("  (no jadx_src for", lab, ")"); continue
    n = 0
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.endswith(".java"): continue
            p = os.path.join(dp, f)
            try:
                for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
                    if re.search(r"joyose", l, re.I):
                        n += 1
                        if n <= 14: print(f"   [{lab}] {p[len(base) + 1:]}:{i}: {l.strip()[:165]}")
            except OSError: pass
    print(f"  [{lab}] total joyose mentions: {n}")
# 4) system side: any SMS-related class mentioning joyose
print("\n== system-side classes that mention both sms/mms and joyose")
for lab in ("miui-services", "miui-framework", "services"):
    base = os.path.join(R, "jadx_src", lab, "sources")
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.endswith(".java"): continue
            p = os.path.join(dp, f)
            try: t = open(p, encoding="utf-8", errors="replace").read()
            except OSError: continue
            if re.search(r"joyose", t, re.I) and re.search(r"\bsms\b|\bmms\b|SmsManager|SmsMessage|Telephony\.Sms", t, re.I):
                print("   ", lab, p[len(base) + 1:])
