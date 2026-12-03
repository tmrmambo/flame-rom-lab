import os, re, sys
R = r"C:\Users\mujica\flame-lab\jadx_src"
# where does Settings decide to show the Xiaomi-account entry, and what does it do when the account package is absent?
pat = re.compile(r"com\.xiaomi\.account|xiaomi_account|XiaomiAccount|MiAccount|AccountSettings|MiuiAccount|ACCOUNT_TYPE|micloud|MiCloud", re.I)
hits = {}
for lab in ("com.android.settings", "com.miui.securitycenter", "com.xiaomi.misettings"):
    base = os.path.join(R, lab)
    if not os.path.isdir(base): print("no src", lab); continue
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.endswith(".java"): continue
            p = os.path.join(dp, f)
            try: t = open(p, encoding="utf-8", errors="replace").read()
            except Exception: continue
            if "com.xiaomi.account" in t or "XiaomiAccountPreference" in f or "MiuiAccount" in f or "AccountPreference" in f:
                hits.setdefault(lab, []).append((os.path.relpath(p, base), t.count("com.xiaomi.account")))
for lab, lst in hits.items():
    print("==", lab, len(lst), "files")
    for p, n in sorted(lst, key=lambda x: -x[1])[:25]: print("   ", n, p)
