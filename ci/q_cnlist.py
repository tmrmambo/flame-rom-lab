import os, re, json, csv, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"; M = os.path.join(R, "bundle", "meta")
PK = ["com.mobiletools.systemhelper", "com.miui.dmregservice", "com.miui.misightservice", "com.miui.securitycenter", "com.miui.guardprovider",
      "com.miui.packageinstaller", "com.miui.global.packageinstaller", "com.google.android.packageinstaller", "com.xiaomi.registration", "com.xiaomi.mtb", "com.miui.tsmclient", "com.miui.sekeytool", "com.miui.vipservice", "com.xiaomi.ab"]
inv = {}
for r in csv.DictReader(open(os.path.join(M, "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
print("== packages from the owner's CN list, present in THIS Intl image?")
for p in PK:
    r = inv.get(p)
    print(f"  {p:42s}", ("PRESENT " + r["part"] + r["path"] + " uid=" + (r["sharedUserId"] or "-") + " net=" + r["internet"]) if r else "absent")
print("\n== same names anywhere (components / manifests / files), in case they exist under another label")
names = ["mobiletools", "systemhelper", "dmregservice", "xiaomi.registration", "tydevice", "richinfo"]
hit = collections.Counter()
for line in open(os.path.join(M, "components.tsv"), encoding="utf-8"):
    for n in names:
        if n in line.lower(): hit[(n, line.split("\t")[2])] += 1
print("  components.tsv:", dict(hit) or "no hits")
idx = json.load(open(os.path.join(R, "analysis", "host_index.json"), encoding="utf-8"))
HOSTS = ["dm.wo.com.cn", "wo.com.cn", "fxltsbl", "event-log.cnbj1.mi-fds.com", "mi-fds.com", "zzhc.vnet.cn", "vnet.cn", "tydevice.com", "detection-aigc", "engine.miui.com", "api.installer.xiaomi.com", "installer.xiaomi.com", "virus-engine.sec", "richinfo", "189.cn", "10086.cn"]
print("\n== hosts from the list, found in any APK / jar / native file of this image")
for q in HOSTS:
    m = [(h, sorted({(k, (l or p).split("/")[-1][:40]) for k, l, p in v})[:6]) for h, v in idx.items() if q in h]
    if m:
        for h, v in m[:6]: print(f"  {h}: {v}")
    else: print(f"  {q}: none")
print("\n== raw string search of the same hosts inside the extracted manifests / rc / xml text tree")
rg = re.compile(r"dm\.wo\.com\.cn|fxltsbl|zzhc\.vnet|tydevice|detection-aigc|mobiletools|dmregservice|xiaomi\.registration|event-log\.cnbj1", re.I)
n = 0
T = os.path.join(R, "bundle", "tree")
for dp, dn, fn in os.walk(T):
    for f in fn:
        if not f.lower().endswith((".xml", ".rc", ".prop", ".json", ".conf", ".txt", ".sh")): continue
        p = os.path.join(dp, f)
        try:
            if os.path.getsize(p) > 3_000_000: continue
            s = open(p, encoding="utf-8", errors="replace").read()
        except Exception: continue
        for m in rg.finditer(s):
            print("  ", os.path.relpath(p, T).replace("\\", "/"), "::", re.sub(r"\s+", " ", s[max(0, m.start() - 70):m.start() + 90])); n += 1
            break
        if n > 25: break
    if n > 25: break
print("  text hits:", n)
print("\n== cust_variant / carrier-specific preinstall mechanism in this image")
for fn in ("build.prop",):
    for dp, dn, fns in os.walk(T):
        if fn in fns and ("product" in dp or "system_ext" in dp or dp.endswith("system")):
            s = open(os.path.join(dp, fn), encoding="utf-8", errors="replace").read()
            for l in s.split("\n"):
                if re.search(r"cust_variant|customized\.region|miui\.region|build\.region|mod_device|ro\.product\.name=", l): print("  ", os.path.relpath(os.path.join(dp, fn), T).replace("\\", "/"), "::", l.strip()[:120])
