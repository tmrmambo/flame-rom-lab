import os, re, collections, csv, json
R = r"C:\Users\mujica\flame-lab"
J = os.path.join(R, "jadx_src")
pat = re.compile(r"call_?record|CallRecord|callrecord|record_?call|isSupportCallRecord|support_call_record|CALL_RECORD|RecordCall|AutoRecord|auto_record|call_recording|CallRecording", re.I)
labels = ["com.android.contacts", "com.android.phone", "com.android.incallui", "com.xiaomi.phone", "com.android.soundrecorder", "com.android.server.telecom", "com.android.settings", "com.miui.securitycenter", "com.xiaomi.aiasst.vision", "com.android.providers.telephony", "com.miui.notes", "com.xiaomi.aicr", "com.xiaomi.aiservice"]
have = [d for d in os.listdir(J)]
print("labels with src:", len(have))
for lab in labels:
    base = os.path.join(J, lab)
    if not os.path.isdir(base): print("(no jadx src)", lab); continue
    hits = collections.Counter(); samples = {}
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.endswith(".java"): continue
            p = os.path.join(dp, f)
            try: t = open(p, encoding="utf-8", errors="replace").read()
            except Exception: continue
            m = pat.findall(t)
            if m:
                hits[os.path.relpath(p, base)] = len(m)
    print(f"\n== {lab}: {len(hits)} files")
    for p, n in hits.most_common(8): print("   ", n, p)
