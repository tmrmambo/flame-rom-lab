d = r"C:\Users\mujica\flame-lab\analysis\DECISIONS.md"
t = open(d, encoding="utf-8").read()
if "Update 2026-12-04 b" not in t:
    t += """

## Update 2026-12-04 b (11 patched + signed APKs built and re-checked; nothing in an image, nothing on a phone)
- TOOL MERGE: ci\\patch_apk.py = P3's variant (methods without access modifier, 2-line PATCH B edits) + a case-exact class lookup by the '.class' line (direct path -> '.1' collision variants -> one-off index). Reason: Windows paths are case-insensitive and apktool renames colliding classes (j1/J1, d7/D7 ...) to 'x.1'; the old path lookup failed or opened the wrong class (camera, xiaomi.phone, securitycenter). Regression: the merged tool's classesN.dex are CRC-identical to the independent builds of all 11 subagent runs.
- BUILD: ci\\build_all.py (patch + sign + decode the OUTPUT again and check every patch; label names normalised because baksmali renames them) -> out\\build\\<pkg>.apk; analysis\\BUILD_MANIFEST.md lists sizes and sha256. 11 of 11 verified. ci\\dex_check.py: class_defs_size of every changed dex equals the original, dex version unchanged, checksum ok, no non-dex entry changed.
- apksigner verify needs --min-sdk-version 28 for securitycenter (its minSdk < 24 makes plain 'verify' demand a v1 signature that we deliberately do not write); the device is API 36 and uses v2/v3.
- OPEN OWNER DECISION D1 (securitycenter P32): cutting the UNGATED upload z5.g.d (srv.sec.intl.miui.com/data/adb) means the 'Install via USB' switch in Developer options can no longer be turned on (the verification needs that server). Optional spec analysis\\patches\\com.miui.securitycenter.optional.json (O01) makes the switch work offline (same code the app runs for region 'eea'). Recommended: include O01 if adb install is used. Not yet merged into the main spec.
- OPEN OWNER DECISION D2: powerkeeper (5 patches) and lbe (1 patch) are built but not yet confirmed for use.
- Known side effects to look for on the phone: AutoStartManagerProvider cloud approval rejected (-3) after the lbe patch; CleanerInstallActivity.c() signature compare against the patched caller; autostart pre-start interception treats re-signed packages as ordinary apps (AppStateManager:1748, PreStartFeedbackImpl:246).
"""
    open(d, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
