import os, re, collections
J = r"C:\Users\mujica\flame-lab\jadx_src"
def src(lab): return os.path.join(J, lab, "sources")
def walk(lab):
    for dp, dn, fn in os.walk(src(lab)):
        for f in fn:
            if f.endswith(".java") and f != "R.java": yield os.path.join(dp, f)
def show(lab, rel, a, b):
    p = os.path.join(src(lab), *rel.split("/"))
    if not os.path.exists(p): print("MISSING", lab, rel); return
    L = open(p, encoding="utf-8", errors="replace").read().split("\n")
    print(f"----- {lab}/{rel} {a}-{b} of {len(L)}")
    for i in range(a - 1, min(b, len(L))): print(f"{i+1}: {L[i].rstrip()[:200]}")
print("######## guardprovider: own package layout")
base = src("com.miui.guardprovider"); tops = collections.Counter()
for p in walk("com.miui.guardprovider"):
    rel = os.path.relpath(p, base).replace("\\", "/").split("/"); tops["/".join(rel[:3])] += 1
print(tops.most_common(14))
show("com.miui.guardprovider", "com/miui/guardprovider/GuardApplication.java", 35, 110)
print("\n######## guardprovider: network / Firebase / url / telemetry lines in OWN classes (com/miui/guardprovider)")
rg = re.compile(r"HttpURLConnection|openConnection|okhttp|https?://|FirebaseApp|FirebaseAnalytics|setAnalyticsCollectionEnabled|Crashlytics|OneTrack|sc_allow_conn|isAllowConnect|WorkManager|Socket\(")
n = 0
for p in walk("com.miui.guardprovider"):
    rel = os.path.relpath(p, base).replace("\\", "/")
    if not rel.startswith("com/miui/guardprovider"): continue
    L = open(p, encoding="utf-8", errors="replace").read().split("\n")
    for i, l in enumerate(L):
        if rg.search(l) and not l.lstrip().startswith("import "):
            print(f"  {rel}:{i+1}: {l.strip()[:190]}"); n += 1
            if n > 45: break
    if n > 45: break
print("\n######## misound: URLs, HTTP and boot/service code in own classes")
bm = src("com.miui.misound"); tops = collections.Counter()
for p in walk("com.miui.misound"):
    rel = os.path.relpath(p, bm).replace("\\", "/").split("/"); tops["/".join(rel[:2])] += 1
print(tops.most_common(10))
n = 0
for p in walk("com.miui.misound"):
    rel = os.path.relpath(p, bm).replace("\\", "/")
    if rel.startswith(("androidx", "kotlin", "com/google", "org/", "okhttp3", "okio")): continue
    L = open(p, encoding="utf-8", errors="replace").read().split("\n")
    for i, l in enumerate(L):
        if re.search(r"HttpURLConnection|openConnection|https?://[a-z]|OneTrack|MiStat|Firebase|getInstalledPackages|getInstalledApplications|requestLocationUpdates|getLastKnownLocation", l) and not l.lstrip().startswith("import "):
            print(f"  {rel}:{i+1}: {l.strip()[:180]}"); n += 1
            if n > 30: break
    if n > 30: break
