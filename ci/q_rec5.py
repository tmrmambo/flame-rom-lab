import os, re, glob
R = r"C:\Users\mujica\flame-lab"
J = os.path.join(R, "jadx_src")
def walk_grep(base, pat, exts, maxhits=10, skipR=True):
    rg = re.compile(pat); n = 0
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.endswith(exts): continue
            if skipR and f == "R.java": continue
            p = os.path.join(dp, f)
            try: lines = open(p, encoding="utf-8", errors="replace").read().split("\n")
            except Exception: continue
            for i, l in enumerate(lines):
                if rg.search(l):
                    print(f"  {os.path.relpath(p, base)}:{i+1}: {l.strip()[:230]}"); n += 1
                    if n >= maxhits: return
print("### config_call_recording resource values (phone resources + overlays) ")
walk_grep(os.path.join(J, "com.android.phone"), r"config_call_recording\b|config_call_stream_recording", (".xml",), 8)
print("### isInCallSupportGlobalCallRecorder / isGoogleDialerDeleted definitions")
for lab in ("com.android.phone", "com.android.contacts", "com.xiaomi.phone"):
    print(" label", lab)
    walk_grep(os.path.join(J, lab), r"isInCallSupportGlobalCallRecorder\(|isGoogleDialerDeleted\(", (".java",), 6)
print("### across ALL labels' framework-ish: files named TelephonyManagerEx")
for lab in os.listdir(J):
    if lab.startswith(("miui-", "miui_", "framework", "services", "telephony")) or "telephony" in lab or "miui-framework" in lab:
        print("  label:", lab)
