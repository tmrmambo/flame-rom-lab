import csv, os, re, collections
R = r"C:\Users\mujica\flame-lab"
FL = os.path.join(R, "bundle", "filelists")
# target = the platform-signed packages we would modify (from the 16 neutralize + a few more), by directory name fragments
targets = {
 "Settings": "com.android.settings", "SystemUI": "com.android.systemui", "MiuiSystemUI": "com.android.systemui",
 "TeleService": "com.android.phone", "Provision": "com.android.provision", "MIUISecurityCenterGlobal": "com.miui.securitycenter",
 "PowerKeeper": "com.miui.powerkeeper", "GuardProvider": "com.miui.guardprovider", "MiIntentResolver": "com.android.intentresolver",
 "MIUIMiClock": "com.android.deskclock", "MIUINotes": "com.miui.notes", "MIUINotificationCenter": "com.miui.notification",
 "LBE": "com.lbe.security.miui", "HTMLViewer": "com.android.htmlviewer", "MiuiHome": "com.miui.home", "SecurityCoreAdd": "com.miui.securitycore",
}
rows = []
for part in ["system_ext", "system", "product", "mi_ext", "vendor", "odm"]:
    p = os.path.join(FL, part + ".tsv")
    for r in csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"):
        rows.append((part, r["path"], r["type"], r["size"], r["selinux"]))
print("total entries", len(rows))
# 1) sidecar / compiled artefact extensions anywhere
ext = collections.Counter()
for part, path, t, size, se in rows:
    if t != "f": continue
    m = re.search(r"\.(fsv_meta|fsv_sig|odex|vdex|art|oat|prof|dm|digests|idsig|sig|avbmeta)$", path)
    if m: ext[(m.group(1))] += 1
print("sidecar/compiled files by extension:", dict(ext))
# 2) for each target APK dir: list everything next to the apk
apks = [(part, path, size) for part, path, t, size, se in rows if t == "f" and path.endswith(".apk") and any(("/" + k + "/") in path for k in targets)]
seen = set()
for part, path, size in sorted(apks, key=lambda x: x[1]):
    d = os.path.dirname(path)
    if (part, d) in seen: continue
    seen.add((part, d))
    sib = [(pp, ss) for (pa, pp, t, ss, se) in rows if pa == part and t == "f" and os.path.dirname(pp).startswith(d) ]
    print(f"\n[{part}] {d}   ({len(sib)} files under)")
    for pp, ss in sib[:14]:
        print("     ", pp[len(d):], ss)
# 3) general: does any APK in system partitions have a .fsv_meta sibling?
fsv = [(part, path) for part, path, t, size, se in rows if t == "f" and path.endswith(".fsv_meta")]
print("\n.fsv_meta files:", len(fsv)); print([p for _, p in fsv][:15])
