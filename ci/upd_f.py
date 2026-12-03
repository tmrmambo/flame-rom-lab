import os, json, re, csv
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
# 1 action list: settings -> override, joyose already DELETE
a = json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))
for o in a:
    if o["pkg"] == "com.android.settings":
        o["action"] = "SILENCE-OVERRIDE"
        o["why"] = "OWNER 2026-12-03: Settings is NOT patched (if the self-sign route fails there would be no Settings). Cut HeartbeatJobService by component-override; factory-reset / find-device via stub package."
json.dump(a, open(os.path.join(R, "analysis", "action_list.json"), "w"), ensure_ascii=False)
import collections
print(dict(collections.Counter(o["action"] for o in a)))
# 2 regenerate allowlist xml without settings
digest = open(os.path.join(R, "analysis", "signing", "cert_digest.txt")).read().strip()
PK = ["com.android.camera", "com.android.thememanager", "com.miui.core", "com.miui.home", "com.miui.securitycenter", "com.miui.securitycore", "com.xiaomi.misettings", "com.xiaomi.phone", "miui.systemui.plugin"]
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
def xml(lst):
    s = '<?xml version="1.0" encoding="utf-8"?>\n<!-- flame-lab: self-signed replacements of patched system apps. Empty entry = all signature permissions + shared-uid join + platform flag + platform seinfo -->\n<permissions>\n'
    for p in lst: s += f'    <customized-permissions package="{p}" sha256-cert-digest="{digest}"/>\n'
    return s + "</permissions>\n"
prod = [p for p in PK if inv[p]["part"] in ("product", "mi_ext")]
sx = [p for p in PK if inv[p]["part"] == "system_ext"]
open(os.path.join(R, "analysis", "signing", "system_ext_flame_customized.xml"), "w", encoding="utf-8", newline="\n").write(xml(PK))
open(os.path.join(R, "analysis", "signing", "product_flame_customized.xml"), "w", encoding="utf-8", newline="\n").write(xml(prod))
print("system_ext list:", len(PK), "| product list:", len(prod), "| system_ext-partition packages:", sx)
# 3 decisions
p = os.path.join(R, "analysis", "DECISIONS.md"); t = open(p, encoding="utf-8").read()
if "Update 2026-12-03 f" not in t:
    t += """

## Update 2026-12-03 f (OWNER)
- Patching + signing: done LOCALLY. CI only extracts the original APKs and, when the patch is defined, produces UNSIGNED patched APKs; signing happens on the owner's PC (keys\\ never leaves it). Toolchain in tools\\ (Temurin JRE 17, Android build-tools apksigner + zipalign, smali/baksmali), installed without admin rights.
- com.android.settings: NOT patched. Component-override for HeartbeatJobService only. Patched batch = 9 packages: camera, thememanager, miui.core, miui.home, securitycenter, securitycore, misettings, xiaomi.phone, miui.systemui.plugin.
- Allowlist files regenerated: system_ext 9 entries, product 8 entries (analysis\\signing\\).
- Method for patching: change only the dex (baksmali the named class, edit smali, smali back, replace classesN.dex in the original APK zip, remove META-INF signature files, zipalign, apksigner with the local key). Resources are NOT rebuilt (no apktool), so a 170 MB camera APK stays intact. Open: dex version of this firmware vs the smali release.
- PILOT FIRST: flash with allowlist + ONE low-risk patched package; check on the phone before the rest.
"""
    open(p, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
