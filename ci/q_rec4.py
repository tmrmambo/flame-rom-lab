import os, re
J = r"C:\Users\mujica\flame-lab\jadx_src"
def grep(label, pat, files=None, ctx=0, maxhits=12):
    base = os.path.join(J, label); n = 0
    rg = re.compile(pat)
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.endswith(".java") or f == "R.java": continue
            p = os.path.join(dp, f)
            if files and not any(x in p for x in files): continue
            try: lines = open(p, encoding="utf-8", errors="replace").read().split("\n")
            except Exception: continue
            for i, l in enumerate(lines):
                if rg.search(l):
                    print(f"[{label}] {os.path.relpath(p, base)}:{i+1}: {l.strip()[:200]}")
                    n += 1
                    if n >= maxhits: return
print("### where is the unsupport_call_recording_gl flag read")
for lab in ("com.android.phone", "com.android.contacts", "com.xiaomi.phone", "com.android.settings"):
    grep(lab, r"unsupport_call_recording|IS_SUPPORT_CALL_REC|isSupportCallRecord|support_call_record|call_recording_gl", maxhits=6)
print("\n### CallRecordSetting core")
grep("com.android.phone", r"(IS_INTERNATIONAL|isInternational|IS_GLOBAL|CN_REGION|isCn|getRegion|ro\.miui\.region|isSupport|FeatureParser|getBoolean\(\"|unsupport)", files=["CallRecordSetting", "CallFeaturesSetting", "AutoRecordWhiteListSetting"], maxhits=20)
