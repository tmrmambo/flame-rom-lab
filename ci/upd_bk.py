import json, os
R = r"C:\Users\mujica\flame-lab"
a = json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))
for o in a:
    if o["pkg"] == "com.miui.backup":
        o["action"] = "KEEP"; o["why"] = "OWNER 2026-12-03: local backup may stay. Checked: MiStat disabled on Intl (MiStatUtils:62), no HTTP code in own package, only a local Netty server for phone-to-phone / PC transfer, no cloud / push / sync components, no boot receiver. Removes Settings crash F2."
json.dump(a, open(os.path.join(R, "analysis", "action_list.json"), "w"), ensure_ascii=False)
p = os.path.join(R, "analysis", "DECISIONS.md"); t = open(p, encoding="utf-8").read()
if "Update 2026-12-03 c" not in t:
    t += """

## Update 2026-12-03 c (OWNER)
- com.miui.backup (local backup / phone transfer): KEEP. Analysis (jadx): own code has no HTTP client, MiStat is disabled on Intl builds (MiStatUtils.java:62), network = local Netty server (BRFileHost) for device-to-device / PC transfer, no cloud/push/sync components, no boot receiver, uid android.uid.backup only member. Residual: embedded Xiaomi cloud SDK classes (com.xiaomi 476 files, micloud/compat, cn/kuaipan) are linked but the cloud entry is gated by installed-package checks; keep an eye on it in the phone network capture. Settings fix F2 is no longer needed.
- com.xiaomi.finddevice confirmed as a REMOTE-CONTROL component (remote command receiver, keyguard control, XMPush, FCM, AMap): stays on the delete list. Open problem: factory reset in Settings (F3). Preferred approach: NOT patching Settings (if the untested sign route fails, Settings would not be installed at all). Candidate: tiny stub package serving miui.cloud.finddevice.FindDeviceStatusManager (answers 'not open'); needs the AIDL (IFindDeviceStatusManagerAsync) from the system library; to be designed and verified on the phone.
"""
    open(p, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
