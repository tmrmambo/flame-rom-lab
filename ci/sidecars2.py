import csv, os, re, collections
R = r"C:\Users\mujica\flame-lab"
FL = os.path.join(R, "bundle", "filelists")
fsv = collections.Counter(); apkfsv = []
apk_total = 0; apk_with_oat = 0; apk_no_oat = []
allrows = {}
for part in ["system_ext", "system", "product", "mi_ext", "vendor", "odm"]:
    rows = list(csv.DictReader(open(os.path.join(FL, part + ".tsv"), encoding="utf-8"), delimiter="\t"))
    allrows[part] = rows
    paths = {r["path"] for r in rows if r["type"] == "f"}
    for r in rows:
        if r["type"] != "f": continue
        p = r["path"]
        if p.endswith(".fsv_meta"):
            base = p[:-9]
            kind = os.path.splitext(base)[1]
            fsv[(part, kind)] += 1
            if kind == ".apk": apkfsv.append((part, p))
        if p.endswith(".apk") and ("/app/" in p or "/priv-app/" in p or "/data-app/" in p):
            apk_total += 1
            d = os.path.dirname(p); b = os.path.splitext(os.path.basename(p))[0]
            has = any(q.startswith(d + "/oat/") and q.endswith(".odex") for q in paths) or (d + "/oat") in paths
            if has: apk_with_oat += 1
            else: apk_no_oat.append((part, p))
print("fsv_meta by (partition, kind):", dict(fsv))
print("fsv_meta next to an APK:", len(apkfsv), apkfsv[:5])
print("app APKs:", apk_total, "| with oat/odex dir:", apk_with_oat, "| without:", len(apk_no_oat))
print()
# What does the .fsv_meta look like for jars: size + any hint of a signature file elsewhere?
r = [x for x in allrows["system_ext"] if x["path"].endswith("MiuiBooster.jar.fsv_meta")]
print("example fsv_meta row:", r[:1])
# Does the firmware ship an fs-verity trusted cert (used to verify .fsv_sig style signatures)?
for part, rows in allrows.items():
    for x in rows:
        if re.search(r"/etc/security/fsverity/|fsverity", x["path"]) and x["type"] == "f":
            print("fsverity-related file:", part, x["path"], x["size"])
# Which "app"-like packages named in my target list are among those WITHOUT oat? (profile-only / runtime-compiled)
for k in ["TeleService", "MIUISecurityCenterGlobal", "MIUINotes", "MIUIMiClock", "GuardProvider", "LBE", "MiuiClock", "NotificationCenter"]:
    hit = [(a, b) for a, b in apk_no_oat if ("/" + k) in b]
    print(k, "no-oat:", hit[:3])
