p = r"C:\Users\mujica\flame-lab\.gitignore"
g = open(p, encoding="utf-8").read().split("\n")
for line in ("apks_out/", "tmp/", "out/", "resdump_out/", "dexlist_out/", "sweep_out/", "jadx_out*/", "strings_out/", "keys/"):
    if line not in g: g.append(line)
open(p, "w", encoding="utf-8", newline="\n").write("\n".join(x for x in g if x != "") + "\n")
d = r"C:\Users\mujica\flame-lab\analysis\DECISIONS.md"
t = open(d, encoding="utf-8").read()
if "Update 2026-12-03 i" not in t:
    t += """

## Update 2026-12-03 i (PILOT: htmlviewer patched + signed locally; NOT yet in any image, NOT yet on a phone)
- Pipeline built and exercised on the PC: ci\\patch_apk.py (apktool smali decode -> method body replacement -> rebuild -> swap ONLY the changed classesN.dex into the ORIGINAL zip -> drop META-INF signature -> zipalign -> apksigner v3 with keys\\flame_*). Body check built in (a method must contain exactly the intended instructions); a first run silently left the old code in place (single-line .param bug, found by re-decoding the final APK), fixed, selftest covers it.
- Result out\\HTMLViewer_patched.apk (31.66 MB, apksigner verify OK, v3 only, cert sha256 30:B4:F9:9B...). 2900 of 2901 entries byte-identical to the original; only classes3.dex differs. Re-decoded final APK: the 6 methods contain only the patch body.
- Patch set (analysis\\patches\\htmlviewer.json): Utils.scheduleCloudControlJobs / checkAndExecCloudJobTask, DownloadUtil.accessModuleByPOST -> return-void; Connection.request -> NETWORK_ERROR (choke point for JobTask); HttpClientUtils.postRequest (OTA banner) and HttpUtils.doGetAsyn(int,..) (miit.gov.cn proxy) -> return-void. CloudSettingsProvider and all UI untouched.
- IMAGE FACTS (apks job): system_a is ext4 WITH shared_blocks, 1,399,504,896 bytes, only 1022 free blocks (4 MB); no e2fsdroid in CI, mke2fs + debugfs + mkfs.erofs + lpmake exist. product / system_ext / mi_ext / vendor / odm are EROFS (lz4 0padding, 4K blocks): rebuildable with mkfs.erofs. HTMLViewer is in system_a (ext4): the hard case. The patched APK is 131 KB SMALLER than the original, so in-place replacement of the file's blocks is possible in principle; mke2fs -d would lose the block sharing and may not fit.
- AVB: any modified partition fails verified boot unless vbmeta is flashed with verification disabled (unlocked bootloader needed, it is). Decision pending: flash vbmeta with --disable-verity --disable-verification.
- Open: how the patched file is written into system_a (debugfs write vs raw block overwrite), SELinux label/uid/mode preservation, super.img rebuild (lpmake, Virtual A/B metadata), flash procedure. Tested in CI before anything touches the phone.
"""
    open(d, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
