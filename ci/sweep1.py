import os, re, json, csv, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
J = os.path.join(R, "jadx_src")
out = []
def P(*a):
    s = " ".join(str(x) for x in a); out.append(s); print(s)
# ---------- 1. finddevice stub: where do the real class / AIDL live, how is it bound
P("##### 1. FindDeviceStatusManager + AIDL file names across all decompiled labels")
found = collections.defaultdict(list)
for lab in os.listdir(J):
    for dp, dn, fn in os.walk(os.path.join(J, lab)):
        for f in fn:
            if f.startswith(("FindDeviceStatusManager", "IFindDeviceStatusManager", "IFindDeviceInfo")) and f.endswith(".java"):
                found[lab].append(os.path.relpath(os.path.join(dp, f), os.path.join(J, lab)))
for lab, l in found.items():
    P(" ", lab, len(l), l[:6])
# the micloud-sdk copy with real bind code (Y2 cited FindDeviceStatusManager.java:134-150)
for lab, l in found.items():
    for rel in l:
        if rel.endswith("FindDeviceStatusManager.java"):
            p = os.path.join(J, lab, rel)
            L = open(p, encoding="utf-8", errors="replace").read().split("\n")
            if any("bindService" in x for x in L):
                P("\n-- real bind code in", lab, rel, len(L), "lines")
                for i, x in enumerate(L):
                    if re.search(r"bindService|ComponentName|setPackage|setAction|new Intent|\"com\.|\"miui\.|asInterface|getInterfaceDescriptor|isOpen|class |throw new|await|checkPermission|TIMEOUT", x):
                        P(f"   {i+1}: {x.strip()[:190]}")
# ---------- 2. permission definitions of miui.cloud.finddevice.* : protection levels
P("\n##### 2. defined_perms miui.cloud.finddevice.* (who defines, level)")
for line in open(os.path.join(R, "bundle", "meta", "manifests.jsonl"), encoding="utf-8", errors="replace"):
    if "miui.cloud.finddevice" not in line: continue
    try: d = json.loads(line)
    except Exception: continue
    dp = d.get("defined_perms") or []
    for x in dp:
        s = json.dumps(x, ensure_ascii=False)
        if "finddevice" in s: P("  ", d.get("package"), s[:200])
P("\n##### 3. who USES miui.cloud.finddevice.* permissions (kept packages that would lose the grant)")
uses = collections.defaultdict(set)
for line in open(os.path.join(R, "bundle", "meta", "manifests.jsonl"), encoding="utf-8", errors="replace"):
    if "finddevice" not in line: continue
    try: d = json.loads(line)
    except Exception: continue
    for pm in d.get("perms") or []:
        if "finddevice" in pm: uses[pm].add(d.get("package"))
for pm, s in uses.items(): P("  ", pm, sorted(s))
open(os.path.join(R, "reports", "sweep1.txt"), "w", encoding="utf-8").write("\n".join(out))
