import os, re
J = r"C:\Users\mujica\flame-lab\jadx_src"
# the real runtime FindDeviceStatusManager and its binder contract
for lab in ("miui-framework", "miui-services", "services", "framework"):
    base = os.path.join(J, lab)
    if not os.path.isdir(base): print("(no src)", lab); continue
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if f.startswith("FindDeviceStatusManager") or f in ("IFindDeviceStatusService.java", "FindDeviceStatusService.java"):
                p = os.path.join(dp, f); print("FOUND", lab, os.path.relpath(p, base))
                if f == "FindDeviceStatusManager.java":
                    L = open(p, encoding="utf-8", errors="replace").read().split("\n")
                    for i, l in enumerate(L):
                        if re.search(r"bindService|ComponentName|setPackage|setAction|Intent\(|isOpen|asInterface|throw new|class |\"com\.|getInterfaceDescriptor|TIMEOUT|await|catch", l):
                            print(f"   {i+1}: {l.strip()[:200]}")
