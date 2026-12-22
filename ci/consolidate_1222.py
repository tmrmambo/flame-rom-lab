# -*- coding: utf-8 -*-
# Consolidate the 2026-12-22 session decisions back into analysis/action_list.json.
# New action values introduced this session (on top of the old DELETE/SILENCE-PATCH/SILENCE-OVERRIDE/KEEP):
#   DUMMY-STUB        = content removed, replaced by a no-op stub keeping pkg name/key components (dependency safety)
#   KEEP-UNINSTALLABLE = package stays installed by default, but flagged so the end user can uninstall it themselves on the live device
import json, os
R = r"C:\Users\mujica\flame-lab"
act = {o["pkg"]: o for o in json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))}

DUMMY = {
    "com.xiaomi.joyose": "phone侧NetworkMetricsController绑定它的binder服务,直接删文件风险未验证;改成空壳(保留包名/组件声明,内部不做事)避免潜在绑定失败。仍需配套:本地性能基线固化(见PERF_BASELINE_DRAFT.md)。",
    "com.xiaomi.finddevice": "开机设置向导+Settings恢复出厂设置流程各有未验证的null处理路径;空壳化比整体删除更稳妥。",
    "com.miui.analytics": "全固件约100+处遥测绑定点只抽样验证过一部分,规模最大,空壳化(能响应绑定请求但什么都不做)比整体删除更稳妥。",
}
DELETE_NEWLY_CONFIRMED = {
    "com.mi.android.globallauncher": "本机型固定走miui.home,这个POCO桌面从不会被启用;需配套改一行rc(ro.miui.product.home)。",
    "com.miui.thirdappassistant": "第三方应用助手,持有QUERY_ALL_PACKAGES,无通讯录/短信/定位类敏感权限,owner决定直接删除。",
    "com.miui.compass": "指南针,无任何引用,干净删除。",
    "com.xiaomi.aicr": "小米AI设置页,权限面在'保留可卸载'39项里最大(前后台定位+录音+读短信+读通讯录+通话记录+特权手机状态),owner决定删除。",
    "com.miui.securityadd": "安全中心附件,持有收发短信+特权手机状态(IMEI)+摄像头,权限超出其'辅助入口'定位,owner决定删除。",
    "com.mi.android.globalFileexplorer": "文件管理器,持有特权手机状态(IMEI)+全部账号列表,权限超出其'文件管理'定位;替代方案=固件自带的Google DocumentsUI(已确认预装)。",
    "com.miui.bugreport": "持有READ_LOGS(全系统日志)+真实MAC+小米健康/穿戴设备数据读取+账号管理权限,owner最终确认删除。已知风险:Settings'反馈'入口可能变死链接(不会导致应用崩溃,已逐一核实其余调用方均优雅降级)。",
}
KEEP_PLAIN = {
    "com.android.networkstack.overlay.miui": "联网检测服务器覆盖,owner决定暂时保留不动。",
}

changed = []
for pkg, note in DUMMY.items():
    o = act[pkg]
    o["action"] = "DUMMY-STUB"; o["why"] = "OWNER 2026-12-22: dummy-ize instead of outright delete. " + note
    changed.append((pkg, "DUMMY-STUB"))
for pkg, note in DELETE_NEWLY_CONFIRMED.items():
    o = act[pkg]
    o["action"] = "DELETE"; o["why"] = "OWNER 2026-12-22: confirmed delete (moved from 'keep+uninstallable' staging group). " + note
    changed.append((pkg, "DELETE(confirmed 12-22)"))
for pkg, note in KEEP_PLAIN.items():
    o = act[pkg]
    o["action"] = "KEEP"; o["why"] = "OWNER 2026-12-22: revert to KEEP (staged rollout, not part of delete batch). " + note
    changed.append((pkg, "KEEP"))

# everything else that was in the original "65-delete list" and is NOT in the three dicts above
# and NOT the KEEP_PLAIN row -> stays in the delete list's staging area as KEEP-UNINSTALLABLE
# (we need the list of all 65 original pkgs to know who's "everything else")
ORIGINAL_65 = ["cn.wps.xiaomi.abroad.lite","com.android.networkstack.overlay.miui","com.android.updater","com.facebook.appmanager","com.facebook.services","com.facebook.system","com.indus.appstore","com.mi.android.globallauncher","com.mi.appfinder","com.mi.global.shop","com.mi.globalminusscreen","com.miui.analytics","com.miui.cloudbackup","com.miui.cloudservice","com.miui.micloudsync","com.miui.msa.global","com.miui.securityadd","com.miui.thirdappassistant","com.xiaomi.account","com.xiaomi.bluetooth","com.xiaomi.discover","com.xiaomi.finddevice","com.xiaomi.glgm","com.xiaomi.midrop","com.xiaomi.mipicks","com.xiaomi.payment","com.xiaomi.simactivate.service","com.xiaomi.smarthome","com.xiaomi.xmsf","com.xiaomi.xmsfkeeper","com.android.mms","com.android.printspooler","com.android.soundrecorder","com.mi.android.globalFileexplorer","com.miui.bugreport","com.miui.calculator","com.miui.cleaner","com.miui.compass","com.miui.extraphoto","com.miui.fm","com.miui.fmservice","com.miui.gallery","com.miui.global.packageinstaller","com.miui.mediaeditor","com.miui.mediaviewer","com.miui.phrase","com.miui.player","com.miui.screenrecorder","com.miui.screenshot","com.miui.weather2","com.miui.yellowpage","com.xiaomi.aicr","com.xiaomi.aiservice","com.xiaomi.calendar","com.xiaomi.continuity.sdkapp","com.xiaomi.scanner","com.mi.globallayout","com.milink.service","com.miui.audiomonitor","com.miui.misightservice","com.trustonic.telecoms.setup","com.xiaomi.barrage","com.xiaomi.cameramind","com.xiaomi.joyose","com.xiaomi.mi_connect_service"]
handled = set(DUMMY) | set(DELETE_NEWLY_CONFIRMED) | set(KEEP_PLAIN)
# group1 (direct-delete, confirmed by owner, minus the 3 dummy'd) stays DELETE as-is (no change needed, already DELETE)
GROUP1_STAY_DELETE = ["cn.wps.xiaomi.abroad.lite","com.android.updater","com.facebook.appmanager","com.facebook.services","com.facebook.system","com.indus.appstore","com.miui.cloudbackup","com.miui.cloudservice","com.miui.micloudsync","com.miui.msa.global","com.xiaomi.account","com.xiaomi.discover","com.xiaomi.glgm","com.xiaomi.payment","com.xiaomi.simactivate.service","com.xiaomi.smarthome","com.android.mms","com.miui.global.packageinstaller","com.miui.audiomonitor","com.miui.misightservice","com.trustonic.telecoms.setup","com.xiaomi.bluetooth"]
for pkg in GROUP1_STAY_DELETE:
    handled.add(pkg)
    assert act[pkg]["action"] == "DELETE", (pkg, act[pkg]["action"])

for pkg in ORIGINAL_65:
    if pkg in handled:
        continue
    o = act[pkg]
    o["action"] = "KEEP-UNINSTALLABLE"
    o["why"] = "OWNER 2026-12-22: staged rollout - keep installed, flag as user-uninstallable (miext_removable_apk_info.xml style), let user decide on the live device. " + (o.get("why") or "")
    changed.append((pkg, "KEEP-UNINSTALLABLE"))

json.dump(list(act.values()), open(os.path.join(R, "analysis", "action_list.json"), "w"), ensure_ascii=False)
print("total changed/confirmed rows:", len(changed))
from collections import Counter
print(Counter(c[1].split("(")[0] for c in changed))
for p, c in changed:
    print(" ", c, "|", p)
