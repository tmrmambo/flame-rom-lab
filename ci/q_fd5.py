import os, re
J = r"C:\Users\mujica\flame-lab\jadx_src"
p = os.path.join(J, "com.xiaomi.micloud.sdk", "sources", "miui", "cloud", "finddevice", "FindDeviceStatusManager.java")
L = open(p, encoding="utf-8", errors="replace").read().split("\n")
for i in range(99, 175): print(f"{i+1}: {L[i].rstrip()[:180]}")
print("...")
for i in range(238, 262): print(f"{i+1}: {L[i].rstrip()[:180]}")
print("\n=== IFindDeviceStatusManagerAsync file(s)")
for lab in ("com.xiaomi.finddevice", "com.xiaomi.micloud.sdk", "com.xiaomi.account", "com.android.settings"):
    for dp, dn, fn in os.walk(os.path.join(J, lab)):
        for f in fn:
            if f in ("IFindDeviceStatusManagerAsync.java",):
                q = os.path.join(dp, f); print("FOUND", lab, os.path.relpath(q, os.path.join(J, lab)))
                if lab in ("com.xiaomi.micloud.sdk", "com.xiaomi.finddevice"):
                    S = open(q, encoding="utf-8", errors="replace").read().split("\n")
                    for l in S:
                        if re.search(r"^\s*(void|int|boolean|String|IBinder|FindDevice\w+)\s+\w+\(|DESCRIPTOR|TRANSACTION_", l) and "Proxy" not in l:
                            print("     ", l.strip()[:150])
                    break
