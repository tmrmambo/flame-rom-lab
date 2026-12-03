p = r"C:\Users\mujica\flame-lab\analysis\DECISIONS.md"
t = open(p, encoding="utf-8").read()
if "Update 2026-12-03 g" not in t:
    t += """

## Update 2026-12-03 g (owner's CN watch-list cross-checked against this Intl image; static)
Owner list (CN firmware, not complete): mobiletools.systemhelper (China Unicom DM, dm.wo.com.cn), miui.dmregservice (China Mobile DM, fxltsbl.com, CoAP), misightservice + misight (event-log.cnbj1.mi-fds.com), securitycenter (local anti-fraud library), guardprovider (AI call anti-fraud, detection-aigc.engine.miui.com), miui.packageinstaller (api.installer.xiaomi.com), xiaomi.registration (China Telecom auto-registration, zzhc.vnet.cn, typdm.tydevice.com).
Result on this image: ABSENT packages: systemhelper, dmregservice, com.miui.packageinstaller, xiaomi.registration. None of the hosts dm.wo.com.cn, fxltsbl, zzhc.vnet.cn, tydevice.com, event-log.cnbj1.mi-fds.com, detection-aigc, api.installer.xiaomi.com occurs in any apk, jar or native file. Only inert leftovers by name: package-shareduid-allowlist (xiaomi.registration -> uid.phone), system-ext-permissions-xiaomi.xml privapp block for com.xiaomi.dmregservice (READ_PRIVILEGED_PHONE_STATE), odm cameraopt*.json. (Cleanup optional: removing the privapp block avoids granting a privileged permission to any package that ever appears under that name.)
PRESENT: misightservice (74 vendor host strings incl. api.ad.xiaomi.com, chat.kefu.mi.com; the CN log host is absent; the native misight has no network library; Intl behaviour of the APK NOT analysed yet -> open item), securitycenter / guardprovider (see Z1: gate persist.sys.sc_allow_conn default false; only virus-engine.sec.intl.miui.com, no aigc host), com.miui.global.packageinstaller (Intl counterpart, ad + sec hosts, already on the delete list; the real installer is com.google.android.packageinstaller, no INTERNET).
CN-carrier hosts that DO exist in Intl code: qos.189.cn (hypercomm, operator QoS off on Intl per Z3), pnt.10086.cn (com.android.phone, gate NOT checked), cxzx10086.cn FOTA (mms, deleted). Only relevant with a CN SIM; verify the phone one.
Signing check: definers among the 9 patched packages: 8 are platform-signed; their requesters are platform-signed or non-signature users -> no grant lost by re-signing (relies on the 'platform-signed requester gets signature permissions' branch, PermissionManagerServiceImpl.java:6401, read truncated). miui.core (cert d45f076f) defines 3 permissions, its only kept requester is miui.home (platform) -> fine. miui.home sharedUserId is a resource reference (@0x7f110846), resolve with aapt2 once the APK is local.
"""
    open(p, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
