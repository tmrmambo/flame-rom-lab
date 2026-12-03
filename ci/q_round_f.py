import os, re, csv
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"; J = os.path.join(R, "jadx_src")
def find(lab, name):
    for dp, dn, fn in os.walk(os.path.join(J, lab)):
        if name in fn: return os.path.join(dp, name)
def show(lab, name, a, b):
    p = find(lab, name)
    if not p: print("NOT FOUND", lab, name); return
    L = open(p, encoding="utf-8", errors="replace").read().split("\n")
    print(f"----- {lab}/{os.path.relpath(p, os.path.join(J, lab)).replace(chr(92), '/')} {a}-{b} of {len(L)}")
    for i in range(a - 1, min(b, len(L))): print(f"{i+1}: {L[i].rstrip()[:210]}")
show("com.lbe.security.miui", "DeviceUtil.java", 218, 270)
print()
show("miui-framework", "MiuiSettings.java", 1, 1)
# Privacy.isEnabled implementation
for lab in ("miui-framework",):
    for dp, dn, fn in os.walk(os.path.join(J, lab)):
        for f in fn:
            if f.endswith(".java") and "Privacy" in f and "MiuiSettings" in f:
                p = os.path.join(dp, f); L = open(p, encoding="utf-8", errors="replace").read().split("\n")
                print("FILE", os.path.relpath(p, os.path.join(J, lab)))
                for i, l in enumerate(L):
                    if re.search(r"isEnabled|setPrivacyEnabled|privacy_status|PRIVACY_STATUS|getInt\(|putInt\(", l): print(f"  {i+1}: {l.strip()[:190]}")
print("\n##### where 'privacy_status' is read / written (selected labels)")
n = 0
for lab in ("com.lbe.security.miui", "com.android.htmlviewer", "miui-services", "miui-framework", "com.miui.securitycenter", "com.android.settings"):
    base = os.path.join(J, lab)
    if not os.path.isdir(base): continue
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.endswith(".java"): continue
            p = os.path.join(dp, f)
            try: L = open(p, encoding="utf-8", errors="replace").read().split("\n")
            except Exception: continue
            for i, l in enumerate(L):
                if "privacy_status" in l or "PRIVACY_STATUS" in l:
                    print(f"  {lab}/{os.path.relpath(p, base).replace(chr(92), '/')}:{i+1}: {l.strip()[:180]}"); n += 1
                    break
            if n > 22: break
        if n > 22: break
print("\n##### Z3 ledger rows about upload_log_pref / cross-cutting")
for r in csv.DictReader(open(os.path.join(R, "reports", "Z3", "ledger.csv"), encoding="utf-8", errors="replace")):
    if re.search(r"upload_log_pref|cross", (r.get("target") or "") + (r.get("notes") or ""), re.I):
        print(" ", r.get("id"), r.get("verdict"), (r.get("target") or "")[:80], "|", re.sub(r"\s+", " ", r.get("notes") or "")[:520]); 
