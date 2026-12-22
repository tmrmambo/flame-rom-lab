# -*- coding: utf-8 -*-
import json, os, csv, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
act = {o["pkg"]: o for o in json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))}
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r

# (档位, 功能说明, 删除后的影响/替代方案, 风险依据/为什么判定可删)
# 档位: A=账号云广告统计商店类(与目标直接相关) B=功能App(有谷歌或其他替代,删了掉功能) C=系统联动较深(需要你权衡)
D = {
"com.xiaomi.account": ("A", "小米账号登录", "你没有小米账号，设置里账号入口会变成点了没反应的死按钮(不崩溃)", "账号体系本体，账号相关联网全部随之消失"),
"com.miui.cloudservice": ("A", "小米云服务(通讯录/相册云同步等)", "云同步功能消失，本地数据不受影响", "和 micloudsync 共用同一个系统uid，必须一起删，否则装不上"),
"com.miui.micloudsync": ("A", "小米云同步执行组件", "同上，配合 cloudservice 一起消失", "与 cloudservice 共用uid"),
"com.miui.cloudbackup": ("A", "小米云备份", "云备份消失，本地备份(com.miui.backup)保留，已验证无联网代码", "纯云功能，账号删了它也用不了"),
"com.xiaomi.finddevice": ("A", "小米查找设备(远程锁定/定位/擦除)", "找回手机功能消失(注意: 这不是谷歌的Find My Device, 那个是GMS自带, 不受影响)", "判定为远程控制组件: 远程指令接收、远程锁屏、小米推送、谷歌推送、高德定位全套"),
"com.xiaomi.simactivate.service": ("A", "SIM卡激活状态上报", "无感知功能消失", "纯上报, 无用户可见界面"),
"com.xiaomi.xmsf": ("A", "小米推送框架(MiPush)", "小米系应用(主题商店等)的push通知失效; 谷歌GMS推送(FCM)完全不受影响", "推送通道, 和统计/广告绑定"),
"com.xiaomi.xmsfkeeper": ("A", "xmsf推送的保活辅助进程", "配合xmsf一起消失", "单纯白名单字符串, 无实际功能"),
"com.miui.analytics": ("A", "小米统计(OneTrack)本体", "全系统约100多处统计调用方会按'缺失'处理, 静默失败不崩溃", "纯统计上报SDK宿主，删它相当于一刀切关掉全系统OneTrack"),
"com.miui.msa.global": ("A", "小米广告服务(MSA广告ID/广告SDK)", "各处的小米广告展示位消失(文件管理器/桌面负一屏等)", "纯广告服务"),
"com.xiaomi.discover": ("A", "系统应用更新器 GetApps(含广告SDK)", "小米系统应用没法通过它自动更新, 改用你手动刷机或应用各自的更新机制", "内置applovin广告SDK + 使用情况统计 + 账号"),
"com.xiaomi.mipicks": ("A", "小米应用商店(GetApps)", "没有小米商店，装机用谷歌Play或你自己装APK", "应用商店=联网+广告+账号三合一"),
"com.indus.appstore": ("A", "Indus应用商店(印度地区)", "印度地区专用商店消失，不影响其他功能", "和mipicks同类, 区域商店"),
"com.xiaomi.glgm": ("A", "游戏中心(小米游戏社区/礼包)", "游戏中心APP消失，不影响任何游戏本身运行", "账号+社区+广告"),
"com.mi.global.shop": ("A", "小米商城(买手机配件用)", "购物入口消失，不影响任何系统功能", "纯购物APP"),
"com.xiaomi.payment": ("A", "小米支付/米币", "没有小米账号本来就用不了，删除无感知", "支付体系，依赖账号"),
"com.mi.globalminusscreen": ("A", "桌面负一屏(左滑那个信息流页面)", "桌面左滑的资讯/小组件页面消失，桌面本体(com.miui.home)不受影响", "负一屏=广告+资讯+账号关联"),
"com.mi.appfinder": ("A", "桌面全局搜索(下拉搜索框)", "桌面下拉搜索变成系统默认搜索或消失，具体看真机测试", "全局搜索会联网拉取建议词和广告"),
"com.miui.thirdappassistant": ("A", "第三方应用助手(自启动提醒等)", "无感知功能消失", "后台辅助服务，低使用率"),
"com.facebook.appmanager": ("A", "Facebook预装组件(你已要求删除)", "无Facebook预装痕迹，自己装App Store版即可", "你明确要求删除的预装第三方APP"),
"com.facebook.services": ("A", "Facebook预装组件(同上)", "同上", "同上"),
"com.facebook.system": ("A", "Facebook安装器组件(同上)", "同上", "同上"),
"com.xiaomi.bluetooth": ("A", "小米蓝牙扩展(耳机弹窗/固件升级/虚拟通话等增值功能)", "蓝牙配对/通话/传文件这些系统基础功能完全不受影响(在另一个系统蓝牙APEX里); 只是小米耳机靠近弹窗、蓝牙固件升级这类增值功能没了", "你已确认删除; 已核实系统蓝牙核心功能在另一个独立组件里, 只有一处可能崩溃的回调风险极低且已有测试清单"),
"com.android.updater": ("A", "系统OTA更新APP", "手机不能在系统内检测/下载官方更新, 以后要靠你自己去官网下载刷机包", "有联网权限, 且你本来就是要自己刷机的玩法, 系统内OTA和自制固件天然冲突"),
"com.mi.android.globallauncher": ("A", "POCO品牌桌面(和miui.home是同一套代码的复制品)", "你的机型本来就是用com.miui.home, 这个POCO桌面从不会被启用, 删除无影响", "纯冗余重复包, 需要同时把rc脚本里的品牌判断逻辑改成固定指向miui.home"),
"com.android.networkstack.overlay.miui": ("A", "联网检测使用的服务器覆盖(把谷歌默认的204检测地址换成小米的)", "联网检测服务器从小米的换回谷歌默认的, 功能完全一样, 只是检测对象换了", "纯粹是把一个谷歌服务地址替换成小米的, 删了就用回谷歌默认, 无功能损失"),
"com.xiaomi.smarthome": ("A", "米家智能家居APP", "如果你用小米智能家居设备, 这个功能会没了; 不用的话无影响", "账号+云控制平台"),
"com.xiaomi.midrop": ("A", "ShareMe局域网文件互传", "手机和手机之间传文件不能用这个App了, 可以用其他隔空传送类工具替代", "文件互传本身有广告SDK"),
"cn.wps.xiaomi.abroad.lite": ("A", "WPS Office Lite预装版", "没有预装WPS, 需要用的话自己去应用商店装", "纯预装第三方办公软件"),
"com.miui.securityadd": ("A", "安全中心附加组件(Game Turbo网页/超级省电启动器)", "这两个附加入口消失, 安全中心本体功能不受影响", "剩下的联网只有Firebase崩溃上报, 风险判定为低但建议真机测试"),
"com.miui.calculator": ("B", "计算器", "需要自己装一个计算器App(如Fossify Calculator等开源App, 或用谷歌计算器)", "系统设置里本来就把它标为'可卸载', 有真实的统计和广告SDK代码"),
"com.miui.gallery": ("B", "相册(查看/管理照片)", "用谷歌相册(Google Photos)替代, 查看图片的功能本身不受影响(单独的图片查看器也保留着)", "相册里嵌有云同步/统计/编辑分享等多项联网功能"),
"com.miui.player": ("B", "音乐播放器", "用其他音乐App(网易云/QQ音乐/YouTube Music等)替代", "纯功能App, 本身无特别需要保留的理由"),
"com.miui.weather2": ("B", "天气APP", "没有天气App, 锁屏/桌面上的天气文字小组件会消失; 可用谷歌天气或其他天气App替代", "联网拉取天气数据+广告"),
"com.xiaomi.calendar": ("B", "日历", "用谷歌日历替代, 功能更完整(支持多账号同步)", "纯日历App, 无保留必要"),
"com.miui.fm": ("B", "收音机(FM radio)", "如果你有线控耳机想听收音机, 这个功能会没了; 现在大部分人也不用这个", "需要硬件天线(耳机线), 多数用户用不到"),
"com.miui.fmservice": ("B", "收音机后台服务", "配合fm一起消失", "同上"),
"com.miui.compass": ("B", "指南针", "没有指南针App, 可以装第三方指南针App替代", "纯工具App, 使用频率低"),
"com.mi.android.globalFileexplorer": ("B", "文件管理器", "靠系统自带的DocumentsUI(文件选择器)管理文件, 或自己装一个文件管理App(如Files by Google)", "AOSP本身有基础文件访问能力, 不是完全没有文件管理"),
"com.xiaomi.scanner": ("B", "扫一扫(二维码/条码)", "可以用谷歌相机自带的扫码, 或Google Lens替代", "纯扫码工具, 替代方案多"),
"com.android.soundrecorder": ("B", "录音机", "普通录音功能没了; **注意: 来电界面的通话录音是独立实现的, 不依赖这个App, 但AI转写/智能摘要功能依赖它, 删了会丢失**", "有统计SDK; 通话录音基础功能(本地mp3)已确认在来电App自己代码里, 不受这个删除影响; 需要真机验证录音入口是否还可用"),
"com.miui.screenrecorder": ("B", "录屏", "没有专门的录屏App; 删除前确认手机有没有其他录屏方式(部分系统有系统级录屏快捷方式)", "静态分析没找到上传代码, 删除风险较低但建议真机确认录屏功能来源"),
"com.miui.mediaeditor": ("B", "截图编辑/图片编辑", "截图后的'编辑'按钮可能失效(没有真机验证), 图片基础查看/分享不受影响", "带AI图像功能和云上传, 但具体截图编辑按钮是否依赖它需要真机测试"),
"com.miui.mediaviewer": ("B", "图片查看器", "图片查看功能需要确认是否转移到相册里(相册同时也删了), 建议真机测试点开图片是什么表现", "纯查看功能, 云端关联部分已确认安全"),
"com.miui.extraphoto": ("B", "相机附加照片功能(如慢动作/延时摄影等后处理)", "相机拍摄本身(含日常拍照模式)不受影响, 只是某些后处理附加功能可能消失", "附属插件性质, 非相机核心功能"),
"com.miui.phrase": ("B", "常用语/剪贴板面板", "打字时的剪贴板快捷面板可能消失, 不影响正常打字输入", "依赖关系在框架层未完全确认, 真机测试剪贴板面板/输入法联动"),
"com.miui.yellowpage": ("B", "黄页/来电号码识别(标记骚扰电话号码)", "来电时不会显示'疑似骚扰电话'这类标记; 基础接听拨号功能不受影响", "号码识别需要联网查询号码库, 有隐私风险"),
"com.android.mms": ("B", "短信APP", "用谷歌Messages(系统里已经预装)收发短信, 功能完全覆盖; **唯一会丢失的是'伪基站短信'的特殊标记功能**", "固件里已经有谷歌Messages作为完整替代"),
"com.android.printspooler": ("B", "打印服务(连接打印机)", "如果你需要从手机直接打印文件, 这个功能会没了", "静态分析没发现任何上报代码, 纯粹因为用得少才建议删, 删除同时要去掉系统的'支持打印'特性声明, 否则会有空等待的问题"),
"com.miui.cleaner": ("B", "垃圾清理工具", "没有一键清理垃圾功能; 系统存储空间管理(AOSP自带storagemanager)保留不受影响", "纯清理工具, 有广告和病毒库云拉取"),
"com.miui.bugreport": ("B", "反馈/BugReport工具", "设置里的'反馈问题'入口和导出诊断日志的快捷方式消失", "纯诊断上报工具, 面向普通用户意义不大"),
"com.miui.global.packageinstaller": ("B", "小米定制安装确认界面(不是真正的安装器)", "安装APK时会用回谷歌原生安装确认界面, 安装APK这个核心功能完全不受影响", "重点: 真正处理安装逻辑的是谷歌的com.google.android.packageinstaller(没有联网权限), 这个包只是外加的一层广告+病毒扫描UI"),
"com.miui.screenshot": ("B", "截屏功能", "**需要真机验证电源+音量减的截屏快捷键是否由这个App处理**, 如果是, 删除后这个快捷键可能失效, 要用其他截屏方式", "这是本清单里少数几个'没验证清楚入口依赖'的项目之一, 建议优先真机测试"),
"com.xiaomi.aicr": ("B", "小米AI相关设置页面", "AI设置页面消失, 其余AI功能(如果来自其他组件)不受影响", "有网络代码, 功能本身非必需"),
"com.xiaomi.aiservice": ("B", "小米AI后台服务", "配合aicr一起消失", "有网络代码"),
"com.xiaomi.continuity.sdkapp": ("B", "跨设备互联SDK应用(Lyra)", "跨设备协同功能(如果你用小米平板/电脑联动)会受影响; 普通单机使用无感知", "互联SDK, 多数用户用不到"),
"com.milink.service": ("C", "投屏/MiPlay/小米互传等互联功能", "控制中心里的投屏磁贴会失效; 没有小米系投屏功能, 可用谷歌Cast或其他投屏App替代", "联网+互联协议栈, 功能有一定实用性, 你需要确认是否常用投屏"),
"com.xiaomi.mi_connect_service": ("C", "小米互联服务(配合milink/trustservice工作)", "和milink一起消失, 互联协同功能没了", "和milink是配套关系, 不能只删一个"),
"com.xiaomi.barrage": ("C", "游戏/视频弹幕通知悬浮窗", "游戏里弹幕提醒功能没了(小米游戏手机特色功能), 不影响游戏本身", "常驻后台+读取全部通知内容的权限, 但静态分析没找到任何联网上传代码, 纯粹是权限范围大需要你权衡"),
"com.xiaomi.cameramind": ("C", "相机启动加速场景识别", "相机冷启动速度可能变慢一点点(提前预加载功能没了), 拍照功能本身不受影响", "联网下发场景优化参数, 影响极小"),
"com.miui.audiomonitor": ("C", "音频监控服务(配合蓝牙录像等场景)", "极少数场景(如通话时用蓝牙耳机同时录像)可能受影响, 日常打电话/听歌不受影响", "**没有真机验证清楚它具体绑定在哪个通话/录制流程里**, 建议真机测试打电话+蓝牙耳机+录像这个组合场景"),
"com.trustonic.telecoms.setup": ("C", "运营商远程锁机/配置(第三方Trustonic公司的, 不是小米的)", "无感知功能消失(这本来就是面向运营商合约机的远程管控功能, 普通购机用户用不到)", "判定为远程控制组件: 能远程重启/恢复出厂/下发配置指令, 而且是第三方公司可以远程操作你的手机, 不是小米"),
"com.mi.globallayout": ("C", "小米全局布局服务(用途未完全查清)", "无法确定具体影响, 因为没有反编译分析过它的代码", "**这是65个删除项里唯一一个'没有读过源码, 只凭清单上的权限判断'的, 有联网权限和开机自启, 建议你知道这个不确定性"),
"com.xiaomi.joyose": ("C(性能相关,需配套操作)", "游戏性能调度引擎(游戏加速Game Turbo的boost能力 + 温度/电量帧率限制的cap能力)", "**游戏加速功能会消失, 且需要你额外手动整理一套本地性能基线来替代它原来云端下发的参数, 这件事目前还没做**", "判定为远程性能云控, 按你的要求删除; 但删除前最好先完成'本地性能策略固化'这个配套任务, 否则可能连带丢失一些本地也在用的默认值"),
"com.miui.misightservice": ("C", "系统质量监控/错误上报服务(Java层APK)", "系统崩溃/异常的上报功能消失; **注意: 对应的原生守护进程misight保留不动(它没有联网代码, 和硬件HAL有绑定关系, 删除风险更高所以没有动它)**", "它自己定义的3个权限没有任何保留的包在用, 系统服务连接的是原生misight进程而不是这个APK, 删除风险判定为低"),
}
missing = []
for pkg in sorted(act):
    if act[pkg]["action"] == "DELETE" and pkg not in D: missing.append(pkg)
print("DELETE packages without a description:", missing)

rows = []
for pkg, (tier, func, impact, risk) in D.items():
    if act.get(pkg, {}).get("action") != "DELETE":
        print("  (skip, not currently DELETE):", pkg); continue
    r = inv.get(pkg, {})
    rows.append([tier, pkg, r.get("part", "") + r.get("path", ""), func, impact, risk])
rows.sort(key=lambda x: (x[0][0], x[1]))
out = r"C:\Users\mujica\Pictures\flame\delete_list_detail.csv"
with open(out, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["档位", "包名", "位置", "对应功能", "删除后的影响/替代方案", "判定依据"])
    w.writerows(rows)
print("written", out, len(rows), "rows")
print(collections.Counter(r[0][0] for r in rows))
