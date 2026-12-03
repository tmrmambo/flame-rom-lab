import os, re, csv, json, glob, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"; M = os.path.join(R, "bundle", "meta"); J = os.path.join(R, "jadx_src")
out = []
def P(*a):
    s = " ".join(str(x) for x in a); out.append(s); print(s)
comps = collections.defaultdict(list)
for line in open(os.path.join(M, "components.tsv"), encoding="utf-8"):
    f = line.rstrip("\n").split("\t")
    if len(f) >= 5: comps[f[2]].append(f + [""] * (12 - len(f)))
P("jadx labels present:", [d for d in ("com.miui.guardprovider", "com.miui.misightservice", "com.miui.daemon", "com.android.htmlviewer", "com.android.intentresolver", "com.android.storagemanager", "com.miui.misound", "com.miui.powerkeeper", "com.lbe.security.miui", "com.android.phone", "com.android.systemui", "com.miui.notification", "com.miui.notes", "com.android.contacts", "com.android.deskclock", "com.xiaomi.trustservice") if os.path.isdir(os.path.join(J, d))])
P("\n##### 1. guardprovider: ALL components (kind name exported process perm actions)")
for f in comps["com.miui.guardprovider"]:
    P(f"  {f[3]:8s} {f[4].replace('com.miui.guardprovider.', '~'):62s} exp={f[5]:5s} proc={f[7]:10s} perm={f[8][:34]:34s} act={f[10][:60]}")
P("\n##### 2. securitycenter components that run in a process containing 'remote'")
procs = collections.Counter(f[7] or "(main)" for f in comps["com.miui.securitycenter"])
P("  process histogram:", dict(procs))
for f in comps["com.miui.securitycenter"]:
    if "remote" in (f[7] or "").lower():
        P(f"  {f[3]:8s} {f[4].replace('com.miui.securitycenter.', '~'):70s} exp={f[5]:5s} proc={f[7]}")
P("\n##### 3. AiGuard anywhere (class names / strings) in the whole image components + jadx guardprovider")
for pk, l in comps.items():
    for f in l:
        if re.search(r"aiguard|AiGuard|aigc", f[4], re.I): P("  ", pk, f[3], f[4])
base = os.path.join(J, "com.miui.guardprovider", "sources")
if os.path.isdir(base):
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if re.search(r"AiGuard|aiguard", f, re.I): P("   file:", os.path.relpath(os.path.join(dp, f), base).replace("\\", "/"), os.path.getsize(os.path.join(dp, f)))
open(os.path.join(R, "reports", "round_a.txt"), "w", encoding="utf-8").write("\n".join(out))
