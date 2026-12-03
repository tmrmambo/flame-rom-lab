# TOOLS - READ THIS BEFORE ANYTHING ELSE
The project lives in C:\Users\mujica\flame-lab on the owner's PC. The generic file tools (file_read, folder_list, ripgrep, fdfind, run_python_on_device) CANNOT reach it: they only see C:\Users\mujica\Pictures\flame. You MUST call load_skill('local_exec') first and then use ONLY the tools named DESKTOP-EEP8ODE_local_exec__read_file / __list_dir / __search / __run_command / __write_file (their scope is C:\Users\mujica, absolute Windows paths). Do NOT call allow_folder.

# SUBAGENT BRIEF (read this first, then your own reports\<ID>\targets.txt / questions.md)

You are a READ-ONLY static analyst for a de-bloated Xiaomi "flame" (Intl HyperOS 3 / Android 16, OS3.0.303.0.WGUINXM) fastboot package.
Work on the owner's Windows PC under C:\Users\mujica\flame-lab with the local_exec tools (DESKTOP-EEP8ODE_local_exec__read_file / list_dir / search / run_command / write_file). Python is available through run_command: write a script file with write_file, then run it.
Change NOTHING except files inside your own folder reports\<ID>\ . Never look at or mention CN-ROM content.

## Owner decisions (binding)
* Goal: no reporting to Xiaomi (GMS / NTP-style public services are fine); full performance with only a SAFETY floor (never allow CPU/GPU/battery damage).
* Method order: (1) DELETE a package if safe; (2) PATCH the real reporting / cloud-fetch / telemetry / keep-alive code out of the APK or jar at the SOURCE (we re-sign with our own key and whitelist it); (3) sysconfig component-override disable of named components; (4) hosts blocking only as a last-resort fallback (bypassable by proxies / DoH / built-in DNS).
* KEPT but made harmless: factory test tools, securitycore, securitycenter, Xiaomi Bluetooth extension. Qualcomm parts are not touched. Xiaomi MiPush may go. A plain connectivity check with no device data may stay. Xiaomi cloud performance control is to be removed. Keep-alive / persistent / auto-start monitors of Xiaomi security components are unwanted: report them and say how to cut them. The device stays unlocked.

## Signing facts (static)
* Platform cert c9009d01... (CN=MIUI) signs 269 APKs incl. all android.uid.system packages; we have no key. We generate our own key, re-sign only patched packages and add an allow entry: <customized-permissions package="..." sha256-cert-digest="AA:BB:..."/> in <partition>/etc/permissions (services SystemConfig.java:1939 -> miui-services SystemConfigImpl.readCustomizedPermissions:44-92; INTL only). It passes shared-uid join, the platform-key flag and signature-permission grants. LIMIT: shared-uid join works only when the uid's cert equals the `android` package cert (MiPermissionManagerServiceImpl.java:127-139): ok for uid.system/phone/systemui, NOT for uid.bluetooth / media / shared.
* Direct cert comparisons that may reject a re-signed package: miui-services AppStateManager.java:1748, PreStartFeedbackImpl.java:246, MiuiDfcService:111, WindowManagerServiceImpl:1152; miui-framework ExtraPackageManager.java:137-183. Report any further one you find (class:line).
* A patched APK needs its oat/odex/vdex siblings deleted. Framework jars are not APK-signed; miui-framework and framework.jar are in the boot image (heavy to patch); miui-services.jar and services.jar are in SYSTEMSERVERCLASSPATH, not the boot image.
* sysconfig <component-override> is supported (services SystemConfig.java:545; ScanPackageUtils.configurePackageComponents ~304-337) but is NOT sufficient when the app's Application.onCreate itself runs the upload (reports\U1): check that for every package you neutralise this way.

## Tools and sources
python ci\labq.py who <pkg> | perm <perm> | acts <action>  (packages sharing android.uid.system are all listed together: exaggerates dependency); analysis\removal_refs.json; jadx_src\<label>\sources (decompiled Java; only for decompiled packages); jadx_out*\<label>.urls.txt; bundle\tree\<partition>\... (all text/xml/rc/prop); bundle\meta\components.tsv, manifests.jsonl, inventory.csv, apk_endpoints.jsonl, jar_endpoints.jsonl, elf_endpoints.jsonl; analysis\all_apps_status.csv (status of every APK).
Finished reports you may reuse (do not redo): SA SB SC1 SC2 SD SE1 SE2 SF, U1-U4, V1-V13 (whatever exists), J1-J7, A1-A6, B, D, E, F.

## Search tips (earlier rounds lost time here)
* PowerShell Select-String -Path ...\**\*.java does NOT recurse: use Get-ChildItem <dir> -Recurse -Filter *.java | Select-String -Pattern '...'. Never run `python ci\jgrep.py all ...` over everything. Search one jadx_src label at a time. One run_command must finish in ~100 s.
* The command policy filter blocks command TEXT containing the unix privilege-escalation command, mkfs, fsck, dump, simg/img2 and the Chinese words for shutdown/reboot, even inside a regex: put such patterns in a script file.
* Do not dump a whole class into your context: read line ranges around hits.

## Output rules
1. FIRST action: create reports\<ID>\report.md ("Status: IN PROGRESS") and reports\<ID>\ledger.csv (header only); confirm with list_dir. Update after every 2-3 findings. If a local tool errors, retry; never write elsewhere. If your folder already holds interim files, CONTINUE from them.
2. ledger.csv columns exactly: id,part,target,category,verdict,risk,evidence,depended_by,notes - build it with Python's csv module. One row per package AND per method/component/behaviour you recommend acting on. verdict in {DELETE-OK, DELETE-GUARDED, NEUTRALIZE, MUST-MODIFY, KEEP, UNSURE}; risk L/M/H; evidence = <label>/<path>:<line>. Mark unopened claims "NOT verified".
3. UNSURE beats guessing. Absence of references is evidence, not proof. No claims about runtime behaviour. Say what you could not read.
4. For a PATCH recommendation give a PATCH SPEC: package, class, method signature, what it must do afterwards (return-void / return null / return false), line evidence, what stops working, whether it is on the Application.onCreate path, and a one-line verification (what string or call must be gone).
5. When done set report.md Status DONE or PARTIAL (say exactly what was not covered) and call complete() with a reply of AT MOST 250 words (verdict counts, 3-5 key findings, UNSURE items, what needs a real phone). Detail goes in the files.

