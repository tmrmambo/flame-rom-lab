import json, os
R = r"C:\Users\mujica\flame-lab"
a = json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))
for o in a:
    if o["pkg"] == "com.miui.misightservice":
        o["action"] = "DELETE"; o["why"] = "OWNER 2026-12-03: remove. Static check: 3 own permissions have no kept requester; only name references are an autostart allow-list (AppOpsManagerInjector:185) and a package-name list in securitycore; system_server talks to the NATIVE misight daemon, not this APK (MiSight.java:14, catch Throwable). Leave init.misight.rc and the native daemon alone (HAL libs link libmisight)."
    if o["pkg"] == "com.android.storagemanager":
        o["action"] = "KEEP"; o["why"] = "No INTERNET permission: cannot send anything. Override not needed."
json.dump(a, open(os.path.join(R, "analysis", "action_list.json"), "w"), ensure_ascii=False)
p = os.path.join(R, "analysis", "DECISIONS.md"); t = open(p, encoding="utf-8").read()
if "Update 2026-12-03 h" not in t:
    t += """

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
"""
    open(p, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
