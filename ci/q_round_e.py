import os, re, csv, json, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"; M = os.path.join(R, "bundle", "meta"); J = os.path.join(R, "jadx_src")
def src(lab): return os.path.join(J, lab, "sources")
def walk(lab):
    for dp, dn, fn in os.walk(src(lab)):
        for f in fn:
            if f.endswith(".java") and f != "R.java": yield os.path.join(dp, f)
# --- misound H/d.java and callers
print("######## misound H/d.java")
p = os.path.join(src("com.miui.misound"), "H", "d.java")
L = open(p, encoding="utf-8", errors="replace").read().split("\n")
for i in range(60, min(len(L), 125)): print(f"{i+1}: {L[i].rstrip()[:190]}")
print("\ncallers of H.d / its methods, and URL-looking strings in own com/miui classes")
base = src("com.miui.misound"); n = 0
for q in walk("com.miui.misound"):
    rel = os.path.relpath(q, base).replace("\\", "/")
    if rel.startswith(("androidx", "kotlin", "miuix", "com/google", "org/")): continue
    LL = open(q, encoding="utf-8", errors="replace").read().split("\n")
    for i, l in enumerate(LL):
        if re.search(r"\bH\.d\b|new d\(\)|d\.d\(|https?://|soundid|SoundId|UpdateSoundId", l) and not l.lstrip().startswith("import "):
            print(f"  {rel}:{i+1}: {l.strip()[:170]}"); n += 1
            if n > 24: break
    if n > 24: break
# --- guardprovider: where does the cloud / engine code live
print("\n######## guardprovider: files holding 'virus-engine' / 'sec.intl' / 'api.sec' strings")
n = 0
for q in walk("com.miui.guardprovider"):
    s = open(q, encoding="utf-8", errors="replace").read()
    if re.search(r"virus-engine|sec\.intl\.miui|api\.sec|engine\.miui", s):
        rel = os.path.relpath(q, src("com.miui.guardprovider")).replace("\\", "/")
        k = [m.group(0) for m in re.finditer(r"https?://[^\"\s]{6,90}", s)][:3]
        print("  ", rel, k); n += 1
        if n > 10: break
print("  own-class listing (com/miui/guardprovider):")
b = src("com.miui.guardprovider"); names = []
for q in walk("com.miui.guardprovider"):
    rel = os.path.relpath(q, b).replace("\\", "/")
    if rel.startswith("com/miui/guardprovider"): names.append(rel.replace("com/miui/guardprovider/", ""))
print("  ", sorted(names)[:80])
# --- cert / partition / uid for phone, lbe, powerkeeper, htmlviewer, daemon
inv = {}
for r in csv.DictReader(open(os.path.join(M, "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
bypath = {}
for r in csv.reader(open(os.path.join(R, "certs_out", "apk_certs.tsv"), encoding="utf-8", errors="replace"), delimiter="\t"):
    if len(r) > 3: bypath[r[0].replace("\\", "/").lstrip("/")] = r[3][:12]
print("\n######## cert / partition / uid")
for pk in ("com.android.phone", "com.lbe.security.miui", "com.miui.powerkeeper", "com.android.htmlviewer", "com.miui.daemon", "com.miui.misound", "com.android.intentresolver", "com.android.systemui", "com.android.deskclock", "com.miui.notification", "com.miui.notes", "com.android.contacts", "com.xiaomi.trustservice"):
    r = inv[pk]; tail = r["part"] + "/" + r["path"].lstrip("/")
    c = next((v for k, v in bypath.items() if k.endswith(tail)), "?")
    print(f"  {pk:32s} {r['part']}{r['path'].split('/')[1] if r['path'].count('/')>1 else ''} cert={c} uid={r['sharedUserId'] or '-'} persistent={r['persistent']}")
