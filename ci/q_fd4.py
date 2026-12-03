import os, re, json
R = r"C:\Users\mujica\flame-lab"
J = os.path.join(R, "jadx_src", "com.xiaomi.finddevice", "sources")
p = os.path.join(J, "com", "xiaomi", "finddevice", "v2", "FindDeviceStatusManagerService.java")
print("exists", os.path.exists(p))
L = open(p, encoding="utf-8", errors="replace").read().split("\n")
print(len(L), "lines")
for i, l in enumerate(L[:140]): print(f"{i+1}: {l.rstrip()[:175]}")
print("\n=== who defines permission miui.cloud.finddevice.AccessFindDevice (level)")
for line in open(os.path.join(R, "bundle", "meta", "manifests.jsonl"), encoding="utf-8", errors="replace"):
    if "miui.cloud.finddevice.AccessFindDevice" in line:
        try: d = json.loads(line)
        except Exception: continue
        dp = d.get("defined_perms")
        s = json.dumps(dp, ensure_ascii=False)
        if "AccessFindDevice" in s:
            for m in re.finditer(r".{0,10}AccessFindDevice.{0,120}", s): print(d.get("package"), "defines:", m.group(0))
        elif "AccessFindDevice" in json.dumps(d.get("perms"), ensure_ascii=False):
            print(d.get("package"), "USES it")
