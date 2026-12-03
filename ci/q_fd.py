import os, re, csv, glob
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
print("== who shares android.uid.backup / android.uid.finddevice-ish")
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] in ("com.miui.backup", "com.xiaomi.finddevice") or (r["sharedUserId"] or "").startswith(("android.uid.backup", "android.uid.finddevice", "android.uid.fi")):
        print(" ", r["package"], r["sharedUserId"], "persistent", r["persistent"], "net", r["internet"], "cert", (r.get("cert_sha256") or r.get("cert") or "")[:8])
base = os.path.join(R, "jadx_src", "com.android.settings", "sources")
hits = []
for dp, dn, fn in os.walk(base):
    for f in fn:
        if f == "FindDeviceStatusManager.java":
            hits.append(os.path.join(dp, f))
print("\nFindDeviceStatusManager copies in Settings:", [os.path.relpath(h, base) for h in hits])
for h in hits[:2]:
    L = open(h, encoding="utf-8", errors="replace").read().split("\n")
    print("-----", os.path.relpath(h, base), len(L), "lines")
    for i, l in enumerate(L):
        if re.search(r"class |bindService|ComponentName|setPackage|setAction|Intent\(|isOpen|Stub!|onServiceConnected|asInterface|getLockState|IFindDevice|throw new|ServiceConnection", l):
            print(f"  {i+1}: {l.strip()[:200]}")
print("\n== the three Settings call sites around runFindDeviceCheckAndDoMasterClean")
p = os.path.join(base, "com", "android", "settings", "MiuiMasterClear.java")
if os.path.exists(p):
    L = open(p, encoding="utf-8", errors="replace").read().split("\n")
    for i in list(range(536, 556)) + list(range(1214, 1232)):
        if i < len(L): print(f"  {i+1}: {L[i].rstrip()[:170]}")
