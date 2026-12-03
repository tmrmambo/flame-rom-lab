import os, zipfile, csv
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
MAP = {"com.lbe.security.miui": "AuthManager_p4", "com.xiaomi.misettings": "MISettings_p4", "com.miui.home": "MiuiHome_p4", "com.miui.powerkeeper": "PowerKeeper_p4",
       "com.miui.securitycore": "SecurityCoreAdd_p4", "com.xiaomi.phone": "HyperPhone_p2", "miui.systemui.plugin": "MIUISystemUIPlugin_p2",
       "com.android.thememanager": "MIUIThemeManagerGlobal_p2", "com.miui.securitycenter": "securitycenter_p3", "com.android.camera": "MiuiCamera_test", "com.miui.core": "XmsCore_test"}
for pkg, t in MAP.items():
    a = os.path.join(R, "out", "build", pkg + ".apk"); b = os.path.join(R, "out", "test", t + ".apk")
    if not (os.path.exists(a) and os.path.exists(b)): print(f"{pkg:28s} skipped (built: {os.path.exists(a)}, subagent build: {os.path.exists(b)})"); continue
    za = zipfile.ZipFile(a); zb = zipfile.ZipFile(b)
    A = {i.filename: i.CRC for i in za.infolist() if i.filename.endswith(".dex")}; B = {i.filename: i.CRC for i in zb.infolist() if i.filename.endswith(".dex")}
    same = sorted(n for n in A if n in B and A[n] == B[n]); diff = sorted(n for n in A if n in B and A[n] != B[n])
    print(f"{pkg:28s} dex identical to the subagent's build: {len(same)}  DIFFERENT: {diff}")
