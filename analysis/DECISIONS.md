# Owner decisions (binding for all later stages)

Source: owner messages, 2026-11-24.

1. Scope: Xiaomi components and the pre-installs Xiaomi pulled in (partners, ads, Facebook pangu etc.).
   **Qualcomm components are NOT touched for now** (CneApp, QCC, QMS config, xtra-daemon, Qualcomm HALs): verdict KEEP / deferred.
   Exception to check: packages that are named Qualcomm/AOSP but carry Xiaomi SDK hosts (e.g. com.qualcomm.location) are
   judged as possibly disguised Xiaomi code (JADX will tell).
2. Connectivity checks: a plain request that carries no sensitive device data may stay. Patching connect.rom.miui.com / baidu
   to Google-only is optional and low priority (do it only if the resource keys are easy to change; never remove the check).
3. Push: the Intl build ships BOTH Google FCM (GMS) and Xiaomi MiPush (com.xiaomi.xmsf + 11 packages with XMPushService).
   Xiaomi push is not needed: Xiaomi packages (xmsf, xmsfkeeper, MiPush services) may be removed with their dependents.
4. Device today runs the CHINA ROM. Intl package is being flashed over it. Never look at / reuse CN firmware content.
5. Firmware partitions: only the "AP part" is packaged. Interpretation (confirm before building):
   included  = super, boot, vendor_boot, dtbo, vbmeta, vbmeta_system, recovery (+ metadata/userdata erase policy)
   excluded  = modem(NON-HLOS), bluetooth(BTFM), dsp, and ALL boot-chain firmware (xbl*, abl, tz, hyp*, aop*, devcfg, keymint,
               featenabler, uefi*, shrm, qupfw, cpucp, multiimg*, storsec, qweslicstore, logfs, ...). persist never.
   Consequence: the device keeps its CN boot chain and CN modem/dsp/bt. Open risk: version compatibility between those and the
   Android 16 Intl vendor image (need the CN ROM version currently installed).
6. Setup wizard stall on CN-hardware: a friend says a version flag lives in `cust` (or similar). Evaluate AFTER the first
   experiment (flash unmodified Intl AP part, observe), not before.

## Update 2026-11-30 (owner decisions, binding)

### Method order for anything that reports to Xiaomi
1. DELETE the package if safe. 2. Otherwise PATCH the reporting / cloud-fetch / keep-alive code out at the SOURCE, then re-sign with our own key
and add a <customized-permissions package=... sha256-cert-digest=.../> allow entry (system_ext + the package's own partition).
3. sysconfig component-override for named components. 4. hosts blocking only as a last-resort fallback (bypassable by proxy / DoH / built-in DNS).

### Per-package decisions
* com.xiaomi.bluetooth (Xiaomi Bluetooth extension): **DELETE.** Also delete overlay MiuiBtRRODeviceConfigOverlay and the 3 privapp entries
  (system/etc/permissions/privapp-permissions-miui-system.xml:49, system_ext/etc/permissions/privapp-permissions-miui-system-ext.xml:98,
  system_ext/etc/permissions/privapp_allowlist_com.xiaomi.bluetooth.xml). NO stub provider for now (see reports\BT_REMOVAL.md: one unguarded call,
  ScanController.onAppleScanResultInternal, only reached by Apple-type advertisements; add a stub provider package only if a phone test crashes).
  Phone test: pair a normal headset, music, HFP call, OPP file send, tethering, toggle BT repeatedly, scan with an AirPods-type device nearby;
  logcat for "An exception was thrown by callback" / FATAL in com.android.bluetooth.
* Factory test tools (longcheertel AutoTest/cit, goodix gftest, fingerprints sensortesttool, silead factorytest, bsp.logmanager, egg, autoinstalls stub): **KEEP**
  (owner: generally harmless). Optional: component-override their boot / network parts.
* com.miui.securitycore, com.miui.securitycenter: **KEEP and make silent** (patch at source; specs in reports\V6, V7). Do not break guardprovider / AdbInstallActivity.
* Qualcomm components: not touched. Google apps: not touched (GMS stays).
* Xiaomi cloud performance control: remove. Keep only a safety floor (mi_thermald + its encrypted thermal-*.conf, thermal HAL, kernel thermal, thermal brightness).
  Thermal files are NOT to be modified without a draft reviewed by the owner (AES-128-CBC, key=IV="thermalopenssl.h", see thermal_out\plain and ci\thermal_dec.py).

### Recommended by analysis, NOT yet confirmed by the owner (do not treat as binding)
* com.miui.calculator: DELETE (no other calculator in the image; owner to add a free offline one). com.android.printspooler: DELETE + remove feature android.software.print
  (vendor/etc/permissions/handheld_core_hardware.xml:52). com.xiaomi.account (+ cloud / finddevice / xmsf group): DELETE (reports\U2, SA).
* Joyose: keep, patch out only the network code (reports\V12). com.miui.home kept, globallauncher deleted with ro.miui.product.home fixed (reports\U4).
* com.android.mms: DELETE-GUARDED (Google Messages is present); note it loses the fake-base-station (FAKECELL) message tag. com.android.contacts: cannot be deleted (only dialer), neutralise by component-override.

### Process
* Subagents: always model=balanced, at most 4-5 per batch, merge tasks where possible. Brief for subagents: analysis\SUBAGENT_BRIEF.md (must use local_exec tools).


## Update 2026-11-30 (list closed, analysis result, NOT owner-confirmed except where marked)
Final per-package list: Pictures\flame\action_list.csv (generated by ci\action_list*.py from all ledgers; 268 Xiaomi/AOSP-family packages; Google 69 and Qualcomm 50 untouched).
Counts: DELETE 82, SILENCE-PATCH 11 (APK must be edited + re-signed), SILENCE-OVERRIDE 15, KEEP 160, open 0.
SILENCE-PATCH: camera, settings (only if override fails), thememanager, miui.core, miui.home, securitycenter, securitycore, joyose, misettings, xiaomi.phone, miui.systemui.plugin.
Closed in the last round (reports X1-X3): thememanager keep+patch (default theme lives in /product/media/theme/default, not in the APK); miui.systemui.plugin keep+patch (OneTrack.isDisable -> true);
xiaomi.phone keep+patch (p029j1.b.handleMessage, p029j1.c.b); miui.aod keep; touchservice, aiasst.vision, soterserver, trustservice delete.
Known gaps: miui.home has no patch spec yet (U4 only gave hosts for FinderController); htmlviewer and SystemUI are in the override bucket although U1 showed override alone is insufficient for htmlviewer
(its Application.onCreate fetches) and SystemUI relies on deleting com.miui.analytics (SDK's own HTTP fallback unverified).
Everything that edits an APK depends on the UNTESTED self-sign + customized-permissions route: first phone test must verify it.


## Update 2026-12-03 (OWNER decision, authoritative)
- Tier A of the delete list (33 packages: accounts, cloud, push, ads, analytics, stores, payment, third-party preloads, updater, POCO launcher, networkstack overlay, entitlement.o2, securityadd, appfinder, minus-screen, thirdappassistant, bluetooth ext.) MAY BE DELETED, BUT ONLY IF the rest of the system stays self-consistent: no crash, no dead buttons. Every deletion needs a per-caller audit (HIDDEN / NOOP / CAUGHT / DEAD-UI / CRASH, and which process) and a concrete fix for every CRASH or DEAD-UI. Audits: reports Y2, Y3, Y4.
- com.miui.android.fashiongallery (lock-screen carousel): owner wants it KEPT. Y1 decides whether it can be kept silent (offline-only). Until then it is NOT on the delete list.
- soter and trustservice are KEPT (trustservice: component-override of rootpub.PubCertRevise + ota.SocidProvision). Tier B (26 functional apps) and tier C (7) are NOT deleted for now; owner will decide per package after the audits.


## Selection principles (owner 2026-12-03, authoritative; supersede 'no one depends on it' as a reason to delete)
A component is removed / silenced only if it meets at least one of:
 P1 CLOUD / REMOTE CONTROL: lets the vendor remotely control or reconfigure the device (not only performance cloud control) and cannot be uninstalled by the user.
 P2 ADS: system-embedded advertising components.
 P3 MONITORING: components that watch the user or the device and report it (examples named by owner: installer that force-uploads package names, audio monitoring).
 P4 SENSITIVE REPORTING: private vendor components that send device / user data home.
NEUTRAL components (network-capable but not dependent on vendor system components and not reporting sensitive data) are KEPT in the daily build.
HARD CONSTRAINT: never remove or break the system permission manager (com.lbe.security.miui and the Security Center parts that serve app-permission control, plus guardprovider's install verification). Security Center components are silenced, not deleted.
TWO BUILDS: (1) DAILY = remove only what meets P1-P4; keep functional apps. (2) MINIMAL = DAILY plus the tier-B/C functional apps and other non-essential vendor apps.
Per-package classification to use from now on: REMOTE-CONTROL / ADS / MONITOR / SENSITIVE-REPORT / NEUTRAL-NET / OFFLINE, with the evidence for the class.


## Update 2026-12-03 b (OWNER, authoritative)
- ALL cloud-control levers (not only performance), ads, monitoring and PURE carrier-telemetry/reporting components: remove as far as possible. Cloud levers can usually not be deleted outright: do a SCOPE analysis first (who consumes the lever), then cut by the cleanest means. VoWiFi / entitlement helpers are NOT telemetry: keep (com.xiaomi.entitlement.o2 back to KEEP).
- Xiaomi cloud suite (account, cloudservice, micloudsync, cloudbackup, backup, finddevice, xmsf ...): DELETE in both builds, but only together with the fixes found in reports\Y2 (F1..F5).
- Security Center family: de-network or remove, but permission management (app permissions, autostart) and traffic-limit control (network assistant) MUST keep working. Deleting securitycenter outright is not acceptable without proof. Scope analysis: reports\Z1.
- Reverse domain scan (ad.intl.xiaomi.com, api.sec.intl.miui.com, tracking.*, data.sec, sdkconfig.*, mistat) is an accepted discovery method; a domain only proves the SDK is linked, activity must be shown (reports\Z3). Outputs: Pictures\flame\reverse_scan.csv, host_to_packages.csv.
- Call recording (Intl): supported. TeleService config_call_recording=true, InCallUI meta-data global_call_recorder=1; blocked only by cust_features unsupport_call_recording_gl in bg, cz, de, es, fr, gr, it, pl, ro. Basic recording is local (InCallUI CallRecorder, mp3). AI recording/transcription needs com.android.soundrecorder. Cloud backup of recordings (CallRecordBackupHelper) goes away with the cloud suite.


## Update 2026-12-03 c (OWNER)
- com.miui.backup (local backup / phone transfer): KEEP. Analysis (jadx): own code has no HTTP client, MiStat is disabled on Intl builds (MiStatUtils.java:62), network = local Netty server (BRFileHost) for device-to-device / PC transfer, no cloud/push/sync components, no boot receiver, uid android.uid.backup only member. Residual: embedded Xiaomi cloud SDK classes (com.xiaomi 476 files, micloud/compat, cn/kuaipan) are linked but the cloud entry is gated by installed-package checks; keep an eye on it in the phone network capture. Settings fix F2 is no longer needed.
- com.xiaomi.finddevice confirmed as a REMOTE-CONTROL component (remote command receiver, keyguard control, XMPush, FCM, AMap): stays on the delete list. Open problem: factory reset in Settings (F3). Preferred approach: NOT patching Settings (if the untested sign route fails, Settings would not be installed at all). Candidate: tiny stub package serving miui.cloud.finddevice.FindDeviceStatusManager (answers 'not open'); needs the AIDL (IFindDeviceStatusManagerAsync) from the system library; to be designed and verified on the phone.


## Update 2026-12-03 d (OWNER)
- com.xiaomi.joyose: DELETE (supersedes the 'keep + patch network code' decision of V12). Condition: the performance policy is then fixed by hand (design task: collect every local baseline, decide values, keep the thermal safety floor; thermal-*.conf draft still needs owner review before use). Joyose's 14 defined permissions: check no kept package still requests them (mms, aicr are on the delete list).
- com.miui.securitycenter: NOT deletable (Z1: permission UI / autostart control, traffic limit + per-app firewall, adb-install verification, app lock are only here; system hard-codes its names). Reduce to local-only by patch (B.L no-op + 3 local fixes). com.miui.securitycore: owner asks whether it can be deleted; features lost = second space, dual apps, gesture shortcuts, AI auto-brightness, maintenance mode; absence has NOT been audited (30+ hard references in system_server/Settings). Open: owner to say which of these features he uses.
- Open conflict to settle: V6 says securitycore OneTrack init (x/m.java:162) is not protected by the Intl check; U3 says it is dead on Intl.


## Update 2026-12-03 e (OWNER: de-network the patched-APK batch; signing review done)
- BATCH (10 packages, joyose removed because it is deleted): camera, settings, thememanager, miui.core, miui.home, securitycenter, securitycore, misettings, xiaomi.phone, miui.systemui.plugin. Goal: nothing may talk to the network on its own.
- Owner note: anti-harassment (antispam inside securitycenter) may report calls / SMS to Xiaomi on CN firmware. Static scan of the Intl build found: cloud-list pull POST api.sec.intl.miui.com/harassIntercept/intercepts (Z0/a.java:63, sends dataVersion), URLFilterPolicy (policy/b.java:66) which makes the PHONE fetch URLs found in SMS, a local report_sms / report_sms_pending table (user-initiated report path, upload not traced). No automatic upload of call-log / SMS content found by name-scan (NOT proof). Both network paths are behind the B.x consent gate (default off) but must be cut in the patch: Z0.a.f() -> return false, policy.b.a(...) -> return input.
- SIGNING MECHANISM (corrected after reading the code, services SystemConfig.java:1940, miui-services SystemConfigImpl.java:44-92, MiPermissionManagerServiceImpl.java:94-161, ScanPackageUtils.java:174-180, Policy.java:87-94):
  * <customized-permissions package= sha256-cert-digest=> is an ALLOWLIST keyed 'pkg:CERTDIGEST' PER PARTITION (vendor / product / system_ext). Only on IS_INTERNATIONAL_BUILD. Digest = sha256 of the DER cert, upper case, colon separated.
  * An EMPTY entry (no <permission> children) = (a) all SIGNATURE-level permissions granted to that package (isCustomizedAllow, only for the package's OWN partition list), (b) may join a shared uid whose signature equals the 'android' package (canJoinSharedUserId: ONLY the system_ext list is consulted), (c) setSignedWithPlatformKey(true), (d) mac_permissions policy matches the platform signer (Policy.getMatchedSeInfo) => seinfo=platform. So NO edit of vendor_mac_permissions.xml is needed (by static reading, not run).
  * Consequences: every patched package needs an entry in a file under /system_ext/etc/permissions/; product-partition packages ALSO need the same entry in a file under /product/etc/permissions/. Never put <permission> children under the same key (would break the uid join). Generated: analysis\signing\system_ext_flame_customized.xml (10 entries), product_flame_customized.xml (8 entries).
  * Not covered by the allowlist: privileged (priv-app) permissions still come from the privapp-permissions xml by package name (unchanged); platform-signature COMPARISONS by byte (checkSignatures('android', pkg)==0) now say 'not platform' for patched packages: AppStateManager.java:1748, PreStartFeedbackImpl.java:246 (autostart pre-start interception treats the patched app as a normal app), MiuiDfcService.java:111. Behavioural side effects, to observe on the phone.
- KEY: ONE key for all patched packages, generated locally with openssl (RSA 4096, 30 years): C:\Users\mujica\flame-lab\keys\ (gitignored, never commit, never print). Cert digest in analysis\signing\cert_digest.txt. Anyone holding the private key can sign an app that this phone treats as platform: keep it private.
- PRECONDITION UNTESTED ON A PHONE: nothing above has been run. First flash should be a PILOT: allowlist xml + ONE low-risk patched package, then check logcat / dumpsys package for signature, uid join, seinfo, permissions, before the other nine.
- Recommendation recorded: do NOT patch com.android.settings (blast radius: if the route fails, Settings vanishes). Cut its HeartbeatJobService by component-override; fix the factory-reset / find-device problem with a stub package instead.


## Update 2026-12-03 f (OWNER)
- Patching + signing: done LOCALLY. CI only extracts the original APKs and, when the patch is defined, produces UNSIGNED patched APKs; signing happens on the owner's PC (keys\ never leaves it). Toolchain in tools\ (Temurin JRE 17, Android build-tools apksigner + zipalign, smali/baksmali), installed without admin rights.
- com.android.settings: NOT patched. Component-override for HeartbeatJobService only. Patched batch = 9 packages: camera, thememanager, miui.core, miui.home, securitycenter, securitycore, misettings, xiaomi.phone, miui.systemui.plugin.
- Allowlist files regenerated: system_ext 9 entries, product 8 entries (analysis\signing\).
- Method for patching: change only the dex (baksmali the named class, edit smali, smali back, replace classesN.dex in the original APK zip, remove META-INF signature files, zipalign, apksigner with the local key). Resources are NOT rebuilt (no apktool), so a 170 MB camera APK stays intact. Open: dex version of this firmware vs the smali release.
- PILOT FIRST: flash with allowlist + ONE low-risk patched package; check on the phone before the rest.


## Update 2026-12-03 g (owner's CN watch-list cross-checked against this Intl image; static)
Owner list (CN firmware, not complete): mobiletools.systemhelper (China Unicom DM, dm.wo.com.cn), miui.dmregservice (China Mobile DM, fxltsbl.com, CoAP), misightservice + misight (event-log.cnbj1.mi-fds.com), securitycenter (local anti-fraud library), guardprovider (AI call anti-fraud, detection-aigc.engine.miui.com), miui.packageinstaller (api.installer.xiaomi.com), xiaomi.registration (China Telecom auto-registration, zzhc.vnet.cn, typdm.tydevice.com).
Result on this image: ABSENT packages: systemhelper, dmregservice, com.miui.packageinstaller, xiaomi.registration. None of the hosts dm.wo.com.cn, fxltsbl, zzhc.vnet.cn, tydevice.com, event-log.cnbj1.mi-fds.com, detection-aigc, api.installer.xiaomi.com occurs in any apk, jar or native file. Only inert leftovers by name: package-shareduid-allowlist (xiaomi.registration -> uid.phone), system-ext-permissions-xiaomi.xml privapp block for com.xiaomi.dmregservice (READ_PRIVILEGED_PHONE_STATE), odm cameraopt*.json. (Cleanup optional: removing the privapp block avoids granting a privileged permission to any package that ever appears under that name.)
PRESENT: misightservice (74 vendor host strings incl. api.ad.xiaomi.com, chat.kefu.mi.com; the CN log host is absent; the native misight has no network library; Intl behaviour of the APK NOT analysed yet -> open item), securitycenter / guardprovider (see Z1: gate persist.sys.sc_allow_conn default false; only virus-engine.sec.intl.miui.com, no aigc host), com.miui.global.packageinstaller (Intl counterpart, ad + sec hosts, already on the delete list; the real installer is com.google.android.packageinstaller, no INTERNET).
CN-carrier hosts that DO exist in Intl code: qos.189.cn (hypercomm, operator QoS off on Intl per Z3), pnt.10086.cn (com.android.phone, gate NOT checked), cxzx10086.cn FOTA (mms, deleted). Only relevant with a CN SIM; verify the phone one.
Signing check: definers among the 9 patched packages: 8 are platform-signed; their requesters are platform-signed or non-signature users -> no grant lost by re-signing (relies on the 'platform-signed requester gets signature permissions' branch, PermissionManagerServiceImpl.java:6401, read truncated). miui.core (cert d45f076f) defines 3 permissions, its only kept requester is miui.home (platform) -> fine. miui.home sharedUserId is a resource reference (@0x7f110846), resolve with aapt2 once the APK is local.


## Update 2026-12-03 h (OWNER questions on the override batch; static analysis)
- guardprovider: no AiGuardService class exists in this image (class list read); the CN host detection-aigc.engine.miui.com is absent. It DOES contain cloud-scan code: CloudScanApkInfo/CloudScanPayload (app info upload for cloud scan), FakeAppReportRequest, ResultReportData, ReportWorker, endpoints api.sec.intl.miui.com/antivirus/{whitelist,viruses} and virus-engine.sec.intl.miui.com. All behind GuardApplication.isAllowConnectNetwork: SC installed AND persist.sys.sc_allow_conn (default false). Closed only as long as nothing sets the property: hence the SC patch B.L -> no-op (the only writer).
- com.miui.securitycenter.remote is a PROCESS name (65 components: powercenter, networkassistant firewall/traffic, antispam, antivirus GuardService, gamebooster, CloudDataUpdateService, SettingsCloudBackupService, RemoteAnalyticsReceiver, MonthReportProvider, GsProvider, SystemAdContentProvider ...), not a hidden package.
- misightservice: DELETE (see action_list). com.miui.packageinstaller: not in this image; com.miui.global.packageinstaller (Intl) stays on the delete list; com.google.android.packageinstaller (no INTERNET) is the only handler of install intents (J3).
- storagemanager: no INTERNET -> nothing to do. misound: only HTTP code = H/d.java generic file downloader (URL passed in by caller, UpdateSoundIdService); no upload found, destination NOT located: leave, capture traffic on the phone.
- daemon: monitoring (MQS upload, 25 report* events forwarded by system_server PerfShielderService) + perf-config consumer. Delete is feasible together with two no-signing jar patches (PerfShielderService / PerfShielderManager.getService) but it also feeds performance defaults (PerfTurbo.default.json NOT read): decide inside the performance-policy design.
- htmlviewer: signed with d45f076f (NOT platform), no shared uid -> re-signing needs no allowlist entry and has the smallest blast radius of all patched APKs (only accessibility, same d45f cert, might lose a signature-level grant, permission level not read). Best PILOT package for the patch+sign+reflash pipeline.
- SIGNING HAZARD (shared uid): the FIRST scanned member of a shared uid sets the uid signature; a later platform-signed member can only join via the allowlist when the uid signature equals the platform cert. uid.system is safe (android package scans first). com.android.phone lives in /system/priv-app and is probably the first uid.phone member: do NOT re-sign it; com.xiaomi.phone (second member) is fine. Not verified on a phone.
- DATA LEVERS (no signing): Settings.Secure privacy_status_com.miui.securitycenter (default 1 when unset, SecurityManagerService.java:867) is read by lbe DeviceUtil.isAllowConnectNetwork (Intl) and, per U1, gates the 4 htmlviewer upload paths; Settings.Secure upload_log_pref gates TeleService PubSub, HyperComm CDC, PowerKeeper upload, InCallUI events, and an UNSET value is treated as enabled by some SDK builds (Z3-020). Idea: a one-shot init service (shell seclabel, like init.rootpub.sh) writing both to 0 at boot. NOT tested; first-boot ordering and whether SC UI reads the same key are open.
- lbe and powerkeeper are platform-signed, uid-less / uid.system (safe): lbe patch DeviceUtil.isAllowConnectNetwork -> false (or the data lever above); powerkeeper: override CloudUpdateJobService + patch TrackerManager.track / UploadManager.uploadLog / ThermalManager.uploadRecord; SimpleSettings is_allow_auto_cloud_sync=false (TrustedAfter 72h: sc_allow_conn alone is not enough).


## Update 2026-12-03 i (PILOT: htmlviewer patched + signed locally; NOT yet in any image, NOT yet on a phone)
- Pipeline built and exercised on the PC: ci\patch_apk.py (apktool smali decode -> method body replacement -> rebuild -> swap ONLY the changed classesN.dex into the ORIGINAL zip -> drop META-INF signature -> zipalign -> apksigner v3 with keys\flame_*). Body check built in (a method must contain exactly the intended instructions); a first run silently left the old code in place (single-line .param bug, found by re-decoding the final APK), fixed, selftest covers it.
- Result out\HTMLViewer_patched.apk (31.66 MB, apksigner verify OK, v3 only, cert sha256 30:B4:F9:9B...). 2900 of 2901 entries byte-identical to the original; only classes3.dex differs. Re-decoded final APK: the 6 methods contain only the patch body.
- Patch set (analysis\patches\htmlviewer.json): Utils.scheduleCloudControlJobs / checkAndExecCloudJobTask, DownloadUtil.accessModuleByPOST -> return-void; Connection.request -> NETWORK_ERROR (choke point for JobTask); HttpClientUtils.postRequest (OTA banner) and HttpUtils.doGetAsyn(int,..) (miit.gov.cn proxy) -> return-void. CloudSettingsProvider and all UI untouched.
- IMAGE FACTS (apks job): system_a is ext4 WITH shared_blocks, 1,399,504,896 bytes, only 1022 free blocks (4 MB); no e2fsdroid in CI, mke2fs + debugfs + mkfs.erofs + lpmake exist. product / system_ext / mi_ext / vendor / odm are EROFS (lz4 0padding, 4K blocks): rebuildable with mkfs.erofs. HTMLViewer is in system_a (ext4): the hard case. The patched APK is 131 KB SMALLER than the original, so in-place replacement of the file's blocks is possible in principle; mke2fs -d would lose the block sharing and may not fit.
- AVB: any modified partition fails verified boot unless vbmeta is flashed with verification disabled (unlocked bootloader needed, it is). Decision pending: flash vbmeta with --disable-verity --disable-verification.
- Open: how the patched file is written into system_a (debugfs write vs raw block overwrite), SELinux label/uid/mode preservation, super.img rebuild (lpmake, Virtual A/B metadata), flash procedure. Tested in CI before anything touches the phone.


## Update 2026-12-03 j (OWNER)
- vbmeta: OK to flash with verification disabled (bootloader is unlocked). The flash step must say so explicitly.
- Repository stays PUBLIC (owner: the firmware is publicly downloadable anyway). The original APKs still travel as 1-day CI artifacts; do not commit APKs, keys\ or images.
- Sweep CI job (run 47095230607) was started with a slow regex set (re.I + a leading [a-z0-9.-]+ class: 13x slower than needed, measured locally on HTMLViewer classes3.dex: 3.5 s vs 0.27 s, same 38 matches) and no checkpointing: when the 150-minute job limit hits, everything is lost. Replaced by lower-case-first matching, a skip list for Google apps (analysis\sweep_skip.txt, 47 dirs), per-250-file flushes, a time budget and an unconditional tar.


## Update 2026-12-03 k (image write-back PROVEN in CI; firmware sweep complete)
IMAGE WRITE-BACK (run 47114682541, system_a.img ext4+shared_blocks, patched HTMLViewer.apk, release asset pilot-htmlviewer-1):
- Method: no rw mount, no filesystem rebuild. For the file's inode: overwrite the data blocks at their physical positions (extent map from debugfs ex), shrink i_size by a raw 4-byte write at the inode location (debugfs imap), and for blocks this inode maps TWICE (self-dedup of shared_blocks; here logical 1622 and 4397 on one physical block) move the single-block extent to one of the 32 now-unused tail blocks (raw ee_start write). Preconditions checked by the script: no block of the file shared with ANOTHER inode (0), extent tree depth 0 and records equal to the debugfs view.
- Result: 7732 image blocks differ from the original (7731 file blocks + 1 inode-table block), nothing else; debugfs dump AND kernel loop-mount read-back both give sha256 cf7e2c49... = the patched APK. e2fsck -fn: one remark only, 'Inode 3934, i_size is 31662150, should be 31797248' (tail blocks stay mapped past the new EOF; no runtime effect). Blockpatch (7732 blocks + numbers, 31.7 MB) is in the CI artifact.
- Still NOT done: super.img rebuild/flash, vbmeta (owner OK: flash vbmeta + vbmeta_system with verity and verification disabled), phone test. The oat/arm64/HTMLViewer.{odex,vdex} next to the APK is now stale (dex checksum of classes3 changed): ART should ignore it and recompile/interpret; delete is not possible with this method (needs fs rewrite). To be observed on the phone.
- Limits: works for ext4 /system only (HTMLViewer). The 9 other patched packages live on EROFS partitions (product / system_ext / mi_ext): those need mkfs.erofs rebuilds of whole partition images (tool exists in CI).
FIRMWARE SWEEP (run 47113490956 as root; the first two runs could not list the 751 */bin dirs: 475 of 5542 ELF files unseen): 12006 files scanned in 5 min, 5526/5542 ELF files (the rest = skipped Google dirs).
- China anti-fraud / real-name / security vocabulary exists ONLY inside already-known apps and two jars: securitycenter, settings, htmlviewer, incallui, contacts, phone, mms, yellowpage, aicr, mediaeditor, smarthome ... plus miui-framework.jar (antifraud, fake_cell, harass), miui-telephony-common.jar (fakecell), and package com.miui.rom (KEEP, not yet examined). NO anti-fraud word in any native executable or native library. No hidden APK/JAR: the 92 zip-like files unknown to the inventory are apex/capex (38+4), theme packs (.mrc/.mtz), AI plugin bundles (mi_ext/product/ai/taiyi/*.taiyi, loaded by aicr/aiservice = on the delete list) and camera models.
- Init: 398 rc services; su_daemon (/system/xbin/su) and mqsasd (/system_ext/xbin/mqsasd) are declared root services in init.miui.ext.rc WITHOUT an executable in the image (dead stanzas, harmless now, would start a root daemon if a su binary is ever added): remove both stanzas (data edit, no signing). 50 more dead stanzas are Qualcomm/AOSP leftovers.
- Native daemons (strings + imports, binstr run 47114867153): no URL in any of shelld, hypsys_system/vendor, misight, millet_monitor, mcd, miuibooster, system_perf_init, dlsc, MI_IC/RIC, mrmd, mtd, tidad, fidoca, mlipayd, sdlog; none imports a network call except local sockets (miuibooster, system_perf_init) / netlink (dlsc, hypsys_vendor). mcd has two host strings (mid.sys.intl.xiaomi.com, mid.sys.miui.com) but no socket/ssl import and sits in its ramdump/debug option table: treated as non-network. misight carries upload-queue logic and cloud-config strings but has no network import: it hands files to Java (misightservice, deleted). libaudiocloudctrl.so is a local key/value XML store (/data/vendor/audio/cloud_control_white_list.xml). Only miupdater (system_ext/bin, links libssl, 3 stanzas oneshot/disabled, root) could do TLS: NOT analysed yet.


## Update 2026-12-04 a (patch-spec round started; tooling)
- Scope: 11 APKs to be dex-patched: camera, thememanager, miui.core, miui.home, securitycenter, securitycore, misettings, xiaomi.phone, miui.systemui.plugin + powerkeeper + lbe (the last two pending the owner's final word; Settings is NOT patched; htmlviewer pilot done).
- Method: specs written against REAL smali names (jadx names are renamed: p029j1.b = j1.b, C3085a0 = a0). Tools: tools\ (JRE17, apktool 3.0.3, build-tools 37), ci\patch_apk.py (body replacement, raw bodies, line edits, --cache, --no-sign, --match-size, exact-size filler), ci\smali_find.py, ci\decode_cache.py; smali caches in tmp\dec_cache (12 APKs, decoded in 5-65 s each). Regression: the new patch_apk.py reproduces the released htmlviewer pilot APK byte for byte (sha256 CF7E2C49...).
- Subagents P1-P4 (balanced) write analysis\patches\<pkg>.json + reports\P*\report.md. Final signed builds are made by the orchestrator, not by subagents.
- miui.home sharedUserId is a resource reference (@0x7f110846): still to resolve (apktool d WITHOUT -r on MiuiHome.apk). The apks CI job could not produce manifest facts (aapt2 missing in that job).
- HTMLViewer original APK is no longer in apks_out (removed when refetching); add it back to analysis\apks_list.txt before the next apks run.


## Update 2026-12-04 b (11 patched + signed APKs built and re-checked; nothing in an image, nothing on a phone)
- TOOL MERGE: ci\patch_apk.py = P3's variant (methods without access modifier, 2-line PATCH B edits) + a case-exact class lookup by the '.class' line (direct path -> '.1' collision variants -> one-off index). Reason: Windows paths are case-insensitive and apktool renames colliding classes (j1/J1, d7/D7 ...) to 'x.1'; the old path lookup failed or opened the wrong class (camera, xiaomi.phone, securitycenter). Regression: the merged tool's classesN.dex are CRC-identical to the independent builds of all 11 subagent runs.
- BUILD: ci\build_all.py (patch + sign + decode the OUTPUT again and check every patch; label names normalised because baksmali renames them) -> out\build\<pkg>.apk; analysis\BUILD_MANIFEST.md lists sizes and sha256. 11 of 11 verified. ci\dex_check.py: class_defs_size of every changed dex equals the original, dex version unchanged, checksum ok, no non-dex entry changed.
- apksigner verify needs --min-sdk-version 28 for securitycenter (its minSdk < 24 makes plain 'verify' demand a v1 signature that we deliberately do not write); the device is API 36 and uses v2/v3.
- OPEN OWNER DECISION D1 (securitycenter P32): cutting the UNGATED upload z5.g.d (srv.sec.intl.miui.com/data/adb) means the 'Install via USB' switch in Developer options can no longer be turned on (the verification needs that server). Optional spec analysis\patches\com.miui.securitycenter.optional.json (O01) makes the switch work offline (same code the app runs for region 'eea'). Recommended: include O01 if adb install is used. Not yet merged into the main spec.
- OPEN OWNER DECISION D2: powerkeeper (5 patches) and lbe (1 patch) are built but not yet confirmed for use.
- Known side effects to look for on the phone: AutoStartManagerProvider cloud approval rejected (-3) after the lbe patch; CleanerInstallActivity.c() signature compare against the patched caller; autostart pre-start interception treats re-signed packages as ordinary apps (AppStateManager:1748, PreStartFeedbackImpl:246).


## Update 2026-12-22 (owner: merge O01, fix "Install via USB")
- com.miui.securitycenter.json: O01 (AdbInstallVerifyActivity.onCreate -> the 'eea' region local-approve path) merged into the MAIN spec. Now 34 patches total. Rebuilt + signed: out\build\com.miui.securitycenter.apk, sha256 d2f2416ba990b12b611f9a55f056b6a0fee71b735679f33fb3185085e1708107, 98,845,481 bytes. Re-verified: all 34 patches present in the output, dex class counts unchanged. com.miui.securitycenter.optional.json is now redundant (kept for the record only; do not apply twice).
- Effect: "Install via USB" (Developer options) can be turned on offline, without a Xiaomi account/server. Still not touched: AdbInstallActivity (parse) and guardprovider's install verification.
- Still not run: ART bytecode verification, any phone test, any image write-back for this package (it lives on an EROFS partition, unlike the htmlviewer pilot).
