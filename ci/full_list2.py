import json, os, csv, collections
R = r"C:\Users\mujica\flame-lab"
full = json.load(open(os.path.join(R, "analysis", "full_list.json"), encoding="utf-8"))
act = {o["pkg"]: o for o in json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))}
# (tier, 中文说明). tier A = 账号/云/推送/广告/统计/商店/支付, 与目标直接相关; B = 功能 App(有替代, 删了掉功能); C = 系统联动较深, 你定
D = {
"com.xiaomi.account":("A","小米账号"),"com.miui.cloudservice":("A","小米云服务(和 micloudsync 共用 uid, 必须一起删)"),"com.miui.micloudsync":("A","小米云同步"),
"com.miui.cloudbackup":("A","小米云备份"),"com.miui.backup":("A","小米本地备份/换机"),"com.xiaomi.finddevice":("A","小米查找设备(含云)"),"com.xiaomi.simactivate.service":("A","SIM 激活上报服务"),
"com.xiaomi.xmsf":("A","小米推送框架(不影响 GMS 推送)"),"com.xiaomi.xmsfkeeper":("A","xmsf 的保活助手"),"com.miui.analytics":("A","小米统计 OneTrack 本体(约 100 处统计调用方都按缺失处理)"),
"com.miui.msa.global":("A","小米广告服务 MSA"),"com.xiaomi.discover":("A","系统应用更新器 GetApps(含广告 SDK)"),"com.xiaomi.mipicks":("A","小米应用商店 GetApps"),"com.indus.appstore":("A","Indus 应用商店(印度)"),
"com.xiaomi.glgm":("A","游戏中心"),"com.mi.global.shop":("A","小米商城"),"com.xiaomi.payment":("A","小米支付/米币"),"com.miui.android.fashiongallery":("A","锁屏杂志/壁纸轮播(含广告)"),
"com.mi.globalminusscreen":("A","负一屏小组件"),"com.mi.appfinder":("A","桌面全局搜索"),"com.miui.thirdappassistant":("A","第三方应用助手"),"com.facebook.appmanager":("A","Facebook 预装(你要求的)"),
"com.facebook.services":("A","Facebook 预装(你要求的)"),"com.facebook.system":("A","Facebook 安装器(你要求的)"),"com.xiaomi.bluetooth":("A","小米蓝牙扩展(你已确认)"),"com.android.updater":("A","系统更新(会失去系统内 OTA)"),
"com.xiaomi.entitlement.o2":("A","O2 运营商热点/VoWiFi 授权"),"com.mi.android.globallauncher":("A","POCO 桌面(重复, 需要同时改 rc 脚本)"),"com.android.networkstack.overlay.miui":("A","联网检测网址覆盖(connect.rom.miui.com, 删后回到谷歌默认)"),
"com.xiaomi.smarthome":("A","米家智能家居"),"com.xiaomi.midrop":("A","ShareMe 文件互传"),"cn.wps.xiaomi.abroad.lite":("A","WPS Lite 预装"),"com.miui.securityadd":("A","安全中心附件(只剩 Firebase 上报)"),
"com.miui.calculator":("B","计算器(要自己装一个)"),"com.miui.gallery":("B","相册(用谷歌相册)"),"com.miui.player":("B","音乐播放器"),"com.miui.weather2":("B","天气(锁屏天气文字会消失)"),"com.xiaomi.calendar":("B","日历(用谷歌日历)"),
"com.miui.fm":("B","收音机"),"com.miui.fmservice":("B","收音机服务"),"com.miui.compass":("B","指南针"),"com.mi.android.globalFileexplorer":("B","文件管理(靠系统 DocumentsUI)"),"com.xiaomi.scanner":("B","扫码"),
"com.android.soundrecorder":("B","录音机(通话录音可能依赖, 待真机)"),"com.miui.screenrecorder":("B","录屏"),"com.miui.mediaeditor":("B","截图/图片编辑"),"com.miui.mediaviewer":("B","图片查看"),
"com.miui.extraphoto":("B","相机附加照片功能"),"com.miui.phrase":("B","常用语/剪贴板面板"),"com.miui.yellowpage":("B","黄页/来电识别"),"com.android.mms":("B","短信(用谷歌 Messages, 丢伪基站标记)"),
"com.android.printspooler":("B","打印服务(同时要去掉 print 特性声明)"),"com.miui.cleaner":("B","清理(保留 cleanmaster)"),"com.miui.bugreport":("B","反馈/BugReport"),"com.miui.global.packageinstaller":("B","小米安装器(要真机测)"),
"com.miui.screenshot":("B","截屏(电源+音量减是否依赖它没验证, 要真机测)"),"com.xiaomi.aicr":("B","小米 AI 设置页"),"com.xiaomi.aiservice":("B","小米 AI 服务"),"com.xiaomi.continuity.sdkapp":("B","Lyra 跨设备 SDK 应用"),
"com.xiaomi.midrop":("A","ShareMe 文件互传"),
"com.milink.service":("C","投屏/MiPlay/小米互传/互联(控制中心投屏磁贴会失效)"),"com.xiaomi.mi_connect_service":("C","小米互联服务(和 milink 一起)"),"com.xiaomi.barrage":("C","游戏弹幕通知(常驻, 读全部通知, 无联网代码)"),
"com.xiaomi.cameramind":("C","相机启动加速场景(失去相机启动提速)"),"com.miui.audiomonitor":("C","音频监控(电话/蓝牙录像可能绑定, 没验证)"),"com.trustonic.telecoms.setup":("C","Trustonic 运营商锁机/远程控制(第三方, 非小米)"),
"com.mi.globallayout":("C","小米全局布局(有联网和开机接收器, 没反编译, 用途不明)"),
}
# 撤回: 无联网权限/Google/TEE 相关/工厂与系统功能, 证据不足以删除
REVERT = {
"com.android.devicediagnostics":"Google 自己的以旧换新诊断包, 只连 googleapis, 你说过谷歌的不动",
"org.ifaa.aidl.manager":"IFAA 指纹支付认证, 和 TEE 有关, 和 soter 同理不删",
"com.miui.accessibility":"无 INTERNET 权限, 自己不能联网, 是无障碍功能",
"com.android.providers.downloads.ui":"AOSP 下载界面, 不上报",
"com.android.providers.partnerbookmarks":"无联网权限, 只是运营商书签",
"com.android.thememanager.customizethemeconfig.config.overlay":"纯资源覆盖包, 无代码无联网, 主题商店保留则它跟着留",
"com.miui.qr":"设备信息二维码, 无联网权限",
"com.miuix.editor":"文字选择浮动工具栏, 所有应用都用, 无联网权限, 删了风险大于收益",
"com.xiaomi.ugd":"清单里没有可执行内容, 用途不明, 无联网",
"com.wdstechnology.android.kryten":"运营商配置客户端, 无联网权限",
"com.miui.miservice":"服务与反馈入口, 无联网权限",
"com.xiaomi.mtb":"调制解调器测试箱(工程菜单), 你要求保留厂测工具",
"com.xiaomi.aiasst.vision":"30KB 空壳, 无组件, 删了没收益",
"com.xiaomi.touchservice":"自身无联网代码; analytics 删掉后它的统计广播无接收方; 触摸/手写笔引擎, 删它有性能风险",
}
for o in act.values():
    if o["pkg"] in REVERT:
        o["action"] = "KEEP"; o["why"] = "REVERTED from delete: " + REVERT[o["pkg"]]
tier = {}
for o in act.values():
    if o["action"] == "DELETE":
        t = D.get(o["pkg"], ("?", ""))
        tier[o["pkg"]] = t
json.dump(list(act.values()), open(os.path.join(R, "analysis", "action_list.json"), "w"), ensure_ascii=False)
print(collections.Counter(o["action"] for o in act.values()))
missing = [p for p, t in tier.items() if t[0] == "?"]
print("delete w/o tier:", missing)
print("tiers:", collections.Counter(t[0] for t in tier.values()))
ACT = {"DELETE":"删除","SILENCE-PATCH":"保留+改APK","SILENCE-OVERRIDE":"保留+override","KEEP":"保留"}
rows = []
for x in full:
    a = act[x["pkg"]]
    t = tier.get(x["pkg"], ("", ""))
    rows.append([ACT[a["action"]], t[0], x["pkg"], t[1], x["loc"], x["net"], x["plat"], x["uid"], (a.get("why") or "")[:200] if a["action"] != "KEEP" or a.get("why", "").startswith("REVERT") or a["pkg"] in ("com.tencent.soter.soterserver",) else "", x["notes"][:300]])
o = {"删除":0,"保留+改APK":1,"保留+override":2,"保留":3}
rows.sort(key=lambda r: (o[r[0]], r[1], r[2]))
with open(r"C:\Users\mujica\Pictures\flame\full_list.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["处理","档位(A账号云广告/B功能App/C系统联动)","包名","中文说明","位置","联网权限","签名","共享uid","本次修订说明","分析记录摘录"]); w.writerows(rows)
print("written", len(rows))
for tt in "ABC":
    print("\n== tier", tt)
    for p, t in sorted(tier.items()):
        if t[0] == tt: print("  ", p, "-", t[1])
