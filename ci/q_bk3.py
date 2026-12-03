import os, re, collections, json
R = r"C:\Users\mujica\flame-lab"
J = os.path.join(R, "jadx_src")
base = os.path.join(J, "com.miui.backup", "sources")
p = os.path.join(base, "com", "miui", "backup", "utils", "MiStatUtils.java")
L = open(p, encoding="utf-8", errors="replace").read().split("\n")
print("MiStatUtils.java", len(L), "lines; key lines:")
for i, l in enumerate(L):
    if re.search(r"initialize|MiStat\.|StatConfig|setUseSystemStatServer|setIsUploadNetworkAvailable|setChannel|setUploadInterval|isInternational|IS_INTERNATIONAL|import com\.xiaomi|setExceptionCatcherEnabled|setUploadNetworkType|enable|Disable|recordCountEvent\(|recordCalculateEvent", l):
        print(f"  {i+1}: {l.strip()[:200]}")
        if i > 120: break
print("\nBackupApp.onCreate:")
p2 = os.path.join(base, "com", "miui", "backup", "BackupApp.java")
L2 = open(p2, encoding="utf-8", errors="replace").read().split("\n")
for i in range(100, min(len(L2), 150)): print(f"  {i+1}: {L2[i].rstrip()[:170]}")
print("\n== cloud-ish classes under com/miui/backup")
cl = collections.Counter(); ex = {}
rg = re.compile(r"micloud|MiCloud|kuaipan|CloudBackup|cloudbackup|CloudSync|XiaomiAccount|ExtraAccountManager|getXiaomiAccount|cloud", re.I)
for dp, dn, fn in os.walk(os.path.join(base, "com", "miui", "backup")):
    for f in fn:
        if not f.endswith(".java") or f == "R.java": continue
        pp = os.path.join(dp, f); s = open(pp, encoding="utf-8", errors="replace").read()
        k = len(rg.findall(s))
        if k: cl[os.path.relpath(pp, base).replace("\\", "/")] = k
print("files with cloud/account references:", len(cl))
for rel, k in cl.most_common(14): print(f"  {k:3d} {rel}")
print("\n== does the code read a 'cloud' flag / hide cloud entries on Intl?")
rg2 = re.compile(r"IS_INTERNATIONAL_BUILD|isInternational|IS_GLOBAL_BUILD|isGlobal", re.I)
n = 0
for dp, dn, fn in os.walk(os.path.join(base, "com", "miui", "backup")):
    for f in fn:
        if not f.endswith(".java"): continue
        pp = os.path.join(dp, f); LL = open(pp, encoding="utf-8", errors="replace").read().split("\n")
        for i, l in enumerate(LL):
            if rg2.search(l) and "import" not in l:
                print(f"  {os.path.relpath(pp, base)}:{i+1}: {l.strip()[:160]}"); n += 1
                if n >= 14: break
        if n >= 14: break
    if n >= 14: break
