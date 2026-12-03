import os, re, collections
R = r"C:\Users\mujica\flame-lab"
J = os.path.join(R, "jadx_src", "com.miui.securitycenter", "sources")
# antispam: what does it send out? classes under com/miui/antispam, hosts, call-log / sms access
rg_net = re.compile(r"harassIntercept|api\.sec|HttpURLConnection|openConnection|SimpleRequest|WebApi|okhttp|URL\(|upload|report|Upload|Report|cloud|Cloud|sync|Sync|B\.x\(|u0\.b\(|isAllowConnect")
rg_data = re.compile(r"CallLog|call_log|content://sms|Telephony\.Sms|Sms\.|getSmsContent|number|phoneNumber|body|getAddress")
base = os.path.join(J, "com", "miui", "antispam")
cnt = collections.Counter(); samples = {}
for dp, dn, fn in os.walk(base):
    for f in fn:
        if not f.endswith(".java"): continue
        p = os.path.join(dp, f); rel = os.path.relpath(p, J).replace("\\", "/")
        s = open(p, encoding="utf-8", errors="replace").read()
        L = s.split("\n")
        hit = [i for i, l in enumerate(L) if re.search(r"harassIntercept|api\.sec|HttpURLConnection|openConnection|SimpleRequest|WebApiAccessHelper|PrivacyDeclareAndAllowNetworkUtil|AntiSpamCloud|cloudantispam|CloudAntiSpam|reportSpam|ReportSpam|uploadSpam|upload", l)]
        if hit:
            cnt[rel] = len(hit); samples[rel] = [(i + 1, L[i].strip()[:170]) for i in hit[:3]]
print("antispam files with network/upload-ish lines:", len(cnt))
for rel, n in cnt.most_common(25):
    print(f"{n:3d} {rel}")
    for ln, t in samples[rel]: print(f"      {ln}: {t}")
# who else in SC touches antispam + cloud
print("\n=== SC files outside antispam mentioning harass / antispam upload / sms report")
cnt2 = collections.Counter(); smp = {}
for dp, dn, fn in os.walk(J):
    if "com\\miui\\antispam" in dp or "/com/miui/antispam" in dp: continue
    for f in fn:
        if not f.endswith(".java") or f == "R.java": continue
        p = os.path.join(dp, f)
        try: s = open(p, encoding="utf-8", errors="replace").read()
        except Exception: continue
        if re.search(r"harassIntercept|AntiSpam.*(report|upload|cloud)|spam.*(report|upload)|ReportSpam|reportHarass|harass.*report", s, re.I):
            L = s.split("\n")
            h = [i for i, l in enumerate(L) if re.search(r"harassIntercept|ReportSpam|reportHarass|harass.*report|spam.*(report|upload)", l, re.I)]
            if h: cnt2[os.path.relpath(p, J).replace("\\", "/")] = len(h); smp[os.path.relpath(p, J).replace("\\", "/")] = [(i + 1, L[i].strip()[:170]) for i in h[:2]]
for rel, n in cnt2.most_common(12):
    print(f"{n:3d} {rel}")
    for ln, t in smp[rel]: print(f"      {ln}: {t}")
