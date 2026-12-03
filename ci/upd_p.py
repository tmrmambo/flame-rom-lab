p = r"C:\Users\mujica\flame-lab\analysis\DECISIONS.md"
t = open(p, encoding="utf-8").read()
if "Update 2026-12-04 a" not in t:
    t += """

## Update 2026-12-04 a (patch-spec round started; tooling)
- Scope: 11 APKs to be dex-patched: camera, thememanager, miui.core, miui.home, securitycenter, securitycore, misettings, xiaomi.phone, miui.systemui.plugin + powerkeeper + lbe (the last two pending the owner's final word; Settings is NOT patched; htmlviewer pilot done).
- Method: specs written against REAL smali names (jadx names are renamed: p029j1.b = j1.b, C3085a0 = a0). Tools: tools\\ (JRE17, apktool 3.0.3, build-tools 37), ci\\patch_apk.py (body replacement, raw bodies, line edits, --cache, --no-sign, --match-size, exact-size filler), ci\\smali_find.py, ci\\decode_cache.py; smali caches in tmp\\dec_cache (12 APKs, decoded in 5-65 s each). Regression: the new patch_apk.py reproduces the released htmlviewer pilot APK byte for byte (sha256 CF7E2C49...).
- Subagents P1-P4 (balanced) write analysis\\patches\\<pkg>.json + reports\\P*\\report.md. Final signed builds are made by the orchestrator, not by subagents.
- miui.home sharedUserId is a resource reference (@0x7f110846): still to resolve (apktool d WITHOUT -r on MiuiHome.apk). The apks CI job could not produce manifest facts (aapt2 missing in that job).
- HTMLViewer original APK is no longer in apks_out (removed when refetching); add it back to analysis\\apks_list.txt before the next apks run.
"""
    open(p, "w", encoding="utf-8", newline="\n").write(t)
l = open(r"C:\Users\mujica\flame-lab\analysis\apks_list.txt", encoding="utf-8").read().split("\n")
if not any("HTMLViewer" in x for x in l):
    l = ["system|/system/priv-app/HTMLViewer/HTMLViewer.apk"] + [x for x in l if x]
    open(r"C:\Users\mujica\flame-lab\analysis\apks_list.txt", "w", encoding="utf-8", newline="\n").write("\n".join(l) + "\n")
print("ok")
