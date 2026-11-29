import csv, os, re, json, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
PK = "com.xiaomi.joyose"
# 1) manifest facts from inventory + components
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] == PK:
        print("INV", {k: r[k] for k in ["part", "path", "sharedUserId", "persistent", "n_perms", "internet", "net_perms", "n_service", "n_receiver", "n_provider", "boot_receiver"]})
print("\n== components of Joyose (receivers/services/providers with their intent actions)")
for line in open(os.path.join(R, "bundle", "meta", "components.tsv"), encoding="utf-8"):
    f = line.rstrip("\n").split("\t")
    if len(f) >= 5 and f[2] == PK and f[3] in ("receiver", "service", "provider"):
        print("  ", f[3], f[4][-70:], "| exp=", (f[5] if len(f) > 5 else ""), "| perm=", (f[6] if len(f) > 6 else "")[:40], "|", " ".join(f[7:])[:150])
# 2) permissions requested
print("\n== permissions in Joyose manifest (SMS/telephony related)")
for line in open(os.path.join(R, "bundle", "meta", "manifests.jsonl"), encoding="utf-8"):
    try: o = json.loads(line)
    except Exception: continue
    if o.get("path", "").endswith("Joyose.apk"):
        print("  keys:", list(o.keys())[:12])
        txt = json.dumps(o, ensure_ascii=False)
        for m in sorted(set(re.findall(r"android\.permission\.[A-Z_]+|miui\.permission\.[A-Z_]+|com\.[a-z.]+\.permission\.[A-Z_]+", txt))):
            if re.search(r"SMS|MMS|TELEPHONY|PHONE|CALL|CONTACT|BROADCAST|WAP|CELL|RADIO|IMS", m): print("   ", m)
        break
# also the stored manifest text file
mp = os.path.join(R, "bundle", "manifests")
for dp, dn, fn in os.walk(mp):
    for f in fn:
        if f == "Joyose.apk.txt":
            p = os.path.join(dp, f); print("\n== manifest text:", p[len(R) + 1:], os.path.getsize(p), "bytes")
            for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
                if re.search(r"SMS|MMS|WAP_PUSH|TELEPHONY|READ_PHONE|CALL_PHONE|android\.provider\.Telephony|SMS_RECEIVED|DATA_SMS|sms", l, re.I):
                    print(f"   {i}: {l.strip()[:170]}")
# 3) code search in Joyose source
base = os.path.join(R, "jadx_src", "com.xiaomi.joyose", "sources")
rx = re.compile(r"SmsManager|SmsMessage|SMS_RECEIVED|SMS_DELIVER|WAP_PUSH|Telephony\.Sms|content://sms|content://mms|\"sms\"|MmsSms|ISms|isms|sendTextMessage|getMessagesFromIntent|mms\b", re.I)
hits = []
for dp, dn, fn in os.walk(base):
    for f in fn:
        if not f.endswith(".java"): continue
        p = os.path.join(dp, f)
        try:
            for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
                if rx.search(l): hits.append((p[len(base) + 1:], i, l.strip()[:170]))
        except OSError: pass
print("\n== SMS-like hits in Joyose Java:", len(hits))
for h in hits[:40]: print("  ", f"{h[0]}:{h[1]}: {h[2]}")
