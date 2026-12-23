# -*- coding: utf-8 -*-
import json, os, csv
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
act = {o["pkg"]: o for o in json.load(open(os.path.join(R, "analysis", "action_list.json"), encoding="utf-8"))}

# reuse the functional descriptions written earlier this session (func/impact/risk), keyed by pkg
D = {
"com.xiaomi.account": ("小米账号登录", "你没有小米账号，设置里账号入口会变成点了没反应的死按钮(不崩溃)", "账号体系本体，账号相关联网全部随之消失"),
"com.miui.cloudservice": ("小米云服务(通讯录/相册云同步等)", "云同步功能消失，本地数据不受影响", "和 micloudsync 共用同一个系统uid，必须一起删"),
"com.miui.micloudsync": ("小米云同步执行组件", "同上，配合 cloudservice 一起消失", "与 cloudservice 共用uid"),
"com.miui.cloudbackup": ("小米云备份", "云备份消失，本地备份(com.miui.backup)保留", "纯云功能"),
"com.xiaomi.finddevice": ("小米查找设备(远程锁定/定位/擦除)", "找回手机功能消失(不是谷歌的Find My Device,那个是GMS自带)", "判定为远程控制组件"),
"com.xiaomi.simactivate.service": ("SIM卡激活状态上报", "无感知功能消失", "纯上报"),
"com.xiaomi.xmsf": ("小米推送框架(MiPush)", "小米系应用push通知失效,谷歌GMS推送不受影响", "推送通道,和统计/广告绑定"),
"com.xiaomi.xmsfkeeper": ("xmsf推送的保活辅助进程", "配合xmsf一起消失", "纯白名单字符串"),
"com.miui.analytics": ("小米统计(OneTrack)本体", "全系统约100+处统计调用方按'缺失'处理,静默失败不崩溃", "风险太大改为空壳化,见下方DUMMY-STUB说明"),
"com.miui.msa.global": ("小米广告服务(MSA)", "各处小米广告展示位消失", "纯广告服务"),
"com.xiaomi.discover": ("系统应用更新器GetApps(含广告SDK)", "小米系统应用没法自动更新", "applovin广告+使用情况统计+账号"),
"com.xiaomi.mipicks": ("小米应用商店(GetApps)", "没有小米商店,用谷歌Play或自装APK", "应用商店=联网+广告+账号"),
"com.indus.appstore": ("Indus应用商店(印度)", "印度地区专用商店消失", "和mipicks同类"),
"com.xiaomi.glgm": ("游戏中心", "游戏中心APP消失,不影响游戏本身", "账号+社区+广告"),
"com.mi.global.shop": ("小米商城(买配件)", "购物入口消失", "纯购物APP"),
"com.xiaomi.payment": ("小米支付/米币", "没有账号本来就用不了", "支付体系,依赖账号"),
"com.mi.globalminusscreen": ("桌面负一屏(信息流页面)", "桌面左滑资讯/小组件页面消失,桌面本体不受影响", "广告+资讯+账号关联"),
"com.mi.appfinder": ("桌面全局搜索(下拉搜索框)", "下拉搜索变成系统默认或消失", "联网拉取建议词和广告"),
"com.facebook.appmanager": ("Facebook预装组件(owner要求删除)", "无Facebook预装痕迹", "owner明确要求"),
"com.facebook.services": ("Facebook预装组件(同上)", "同上", "同上"),
"com.facebook.system": ("Facebook安装器组件(同上)", "同上", "同上"),
"com.xiaomi.bluetooth": ("小米蓝牙扩展(耳机弹窗/固件升级等增值功能)", "蓝牙配对/通话/传文件基础功能不受影响(在独立组件里)", "已确认删除,核心蓝牙功能独立"),
"com.android.updater": ("系统OTA更新APP", "手机不能在系统内检测/下载官方更新,要自己刷机", "和自制固件玩法天然冲突"),
"com.mi.android.globallauncher": ("POCO品牌桌面(和miui.home同代码复制品)", "本机型固定用miui.home,这个从不会被启用", "需配套改rc(ro.miui.product.home)"),
"com.android.networkstack.overlay.miui": ("联网检测服务器覆盖", "检测服务器从小米换回谷歌默认,功能一样", "owner决定暂时保留不动(KEEP)"),
"com.xiaomi.smarthome": ("米家智能家居APP", "要用智能家居设备的话这个功能没了", "账号+云控制平台,Play商店可重装"),
"com.xiaomi.midrop": ("ShareMe局域网文件互传", "传文件用其他工具替代", "文件互传本身有广告SDK"),
"cn.wps.xiaomi.abroad.lite": ("WPS Office Lite预装版", "没有预装WPS", "纯预装第三方办公软件"),
"com.miui.securityadd": ("安全中心附件(Game Turbo网页/超级省电启动器)", "这两个附加入口消失,安全中心本体不受影响", "权限面超出定位(收发短信+IMEI+摄像头),owner最终确认删除"),
"com.miui.calculator": ("计算器", "需要自己装一个(或用GMS计算器)", "系统设置里本来就标为'可卸载',owner决定走可卸载路线而非直接删"),
"com.miui.gallery": ("相册", "用谷歌相册替代,查看图片功能保留(单独图片查看器)", "owner决定走可卸载路线"),
"com.miui.player": ("音乐播放器", "用其他音乐App替代", "owner决定走可卸载路线"),
"com.miui.weather2": ("天气APP", "锁屏天气文字消失,可用其他天气App", "owner决定走可卸载路线"),
"com.xiaomi.calendar": ("日历", "用谷歌日历替代", "owner决定走可卸载路线"),
"com.miui.fm": ("收音机(FM radio)", "需要线控耳机的用户会受影响", "owner决定走可卸载路线"),
"com.miui.fmservice": ("收音机后台服务", "配合fm一起", "owner决定走可卸载路线"),
"com.miui.compass": ("指南针", "可装第三方指南针App替代(若选择卸载)", "权限/联网核实无违规:唯一的联网是气压计高度校准(查当地气压,需用户先授权定位权限才会触发),无umeng/getui等SDK真实代码(之前字符串扫描误报),owner改判保留可卸载"),
"com.mi.android.globalFileexplorer": ("文件管理器", "靠Google DocumentsUI(已确认预装)或自装文件管理App", "权限面超出定位(IMEI+全部账号列表),owner最终确认删除"),
"com.xiaomi.scanner": ("扫一扫(二维码/条码)", "可用谷歌相机/Google Lens替代", "owner决定走可卸载路线"),
"com.android.soundrecorder": ("录音机", "基础录音功能没了;通话录音基础功能不依赖它,AI转写功能依赖它会丢", "owner决定走可卸载路线"),
"com.miui.screenrecorder": ("录屏", "没有专门录屏App", "owner决定走可卸载路线"),
"com.miui.mediaeditor": ("截图编辑/图片编辑", "截图'编辑'按钮可能失效(未验证)", "owner决定走可卸载路线"),
"com.miui.mediaviewer": ("图片查看器", "图片查看功能需确认是否转移到相册", "owner决定走可卸载路线"),
"com.miui.extraphoto": ("相机附加照片功能(慢动作/延时等)", "相机拍照本身不受影响", "owner决定走可卸载路线"),
"com.miui.phrase": ("常用语/剪贴板面板", "打字剪贴板快捷面板可能消失", "owner决定走可卸载路线"),
"com.miui.yellowpage": ("黄页/来电号码识别", "不显示'疑似骚扰电话'标记,基础接听拨号不受影响", "owner决定走可卸载路线"),
"com.android.mms": ("短信APP", "用谷歌Messages替代(已预装),唯一损失'伪基站短信'标记", "固件已有完整替代"),
"com.android.printspooler": ("打印服务", "需要直接打印文件的功能会没了", "已确认无任何联网/上传代码"),
"com.miui.cleaner": ("垃圾清理工具", "没有一键清理,系统存储管理(AOSP)保留", "owner决定走可卸载路线"),
"com.miui.bugreport": ("反馈/BugReport工具", "'反馈'入口可能变死链接,其余调用方已验证优雅降级", "持有READ_LOGS+真实MAC+健康数据读取权限,owner最终确认删除"),
"com.miui.global.packageinstaller": ("小米定制安装确认界面", "安装APK用回谷歌原生确认界面,安装功能不受影响", "真正安装逻辑是谷歌packageinstaller"),
"com.miui.screenshot": ("截屏功能", "电源+音量减快捷键是否依赖它未验证", "owner决定走可卸载路线"),
"com.xiaomi.aicr": ("小米AI相关设置页面", "AI设置页面消失", "权限面在'可卸载'组里最大(定位+录音+短信+通讯录+通话记录+IMEI),owner最终确认删除"),
"com.xiaomi.aiservice": ("小米AI后台服务", "配合aicr一起", "owner决定走可卸载路线"),
"com.xiaomi.continuity.sdkapp": ("跨设备互联SDK应用(Lyra)", "跨设备协同功能受影响,单机使用无感知", "owner决定走可卸载路线"),
"com.milink.service": ("投屏/MiPlay/小米互传等互联功能", "控制中心投屏磁贴可能受影响", "子代理建议部分裁剪保留,owner最终决定走可卸载路线(不改代码)"),
"com.xiaomi.mi_connect_service": ("小米互联服务(配合milink工作)", "和milink一起受影响", "子代理建议整体删除,owner最终决定走可卸载路线(不改代码)"),
"com.xiaomi.barrage": ("游戏/视频弹幕通知悬浮窗", "游戏弹幕提醒功能没了", "owner决定走可卸载路线"),
"com.xiaomi.cameramind": ("相机启动加速场景识别", "相机冷启动速度可能略慢", "owner决定走可卸载路线"),
"com.trustonic.telecoms.setup": ("运营商远程锁机/配置(第三方,非小米)", "无感知功能消失", "判定为远程控制组件"),
"com.miui.audiomonitor": ("音频监控服务(配合蓝牙录像等场景)", "极少数'蓝牙耳机+录像'组合场景可能受影响,日常打电话/听歌不受影响", "没有真机验证清楚它具体绑定在哪个流程里,owner维持删除"),
"com.mi.globallayout": ("小米全局布局服务(用途未完全查清)", "无法确定具体影响,从未反编译分析过", "owner决定走可卸载路线(唯一一个没读过源码的)"),
"com.xiaomi.joyose": ("游戏性能调度引擎(Game Turbo boost+温度/电量帧率cap)", "游戏加速功能消失;云端下发已被securitycenter总闸锁死,改空壳化而非整体删除", "com.android.phone有真实binder绑定,空壳化降低风险"),
"com.miui.misightservice": ("系统质量监控/错误上报服务(Java层)", "系统崩溃/异常上报功能消失;对应原生进程misight保留不动", "3个自定义权限无任何保留包依赖"),
"com.miui.thirdappassistant": ("第三方应用助手(ExceptionProvider,收集第三方App异常信息推测)", "无感知功能消失", "owner最终确认删除"),
}
DUMMY_NOTE = {
"com.xiaomi.joyose": "空壳化:保留包名/关键组件声明,内部清空逻辑,满足com.android.phone的binder绑定不报错;云端下发本已被securitycenter总闸锁死。",
"com.xiaomi.finddevice": "空壳化:开机向导的null处理路径(Y4轮已确认双重保险安全)+恢复出厂设置流程的未验证绑定路径,留一个空Provider更稳妥。",
"com.miui.analytics": "空壳化:全固件100+处遥测绑定点只抽样验证过一部分,留一个能响应绑定请求但什么都不做的空壳比整体删除更稳妥。",
}
KEEP_UNINSTALL_NOTE = "owner 2026-12-22 决定:保留安装,但配置为用户可自行卸载(miext_removable_apk_info.xml 一类的可卸载清单),出于日常使用便利+分阶段测试考虑;这类包都已核实不持有能读取敏感设备信息的特权权限(个别如aicr/securityadd/bugreport因权限超标已改判直接删除,见DELETE分类)。"

rows = []
for pkg, o in act.items():
    a = o["action"]
    if a not in ("DELETE", "DUMMY-STUB", "KEEP-UNINSTALLABLE"):
        continue
    if pkg not in D and a != "KEEP-UNINSTALLABLE":
        continue
    func, impact, risk = D.get(pkg, ("", "", ""))
    note = ""
    if a == "DUMMY-STUB":
        note = DUMMY_NOTE.get(pkg, "")
    elif a == "KEEP-UNINSTALLABLE":
        note = KEEP_UNINSTALL_NOTE
    rows.append([a, pkg, func, impact, risk, note])

order = {"DELETE": 0, "DUMMY-STUB": 1, "KEEP-UNINSTALLABLE": 2}
rows.sort(key=lambda r: (order[r[0]], r[1]))
out = r"C:\Users\mujica\Pictures\flame\delete_list_detail_1222_v2.csv"
with open(out, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["最终处理方式", "包名", "对应功能", "删除/保留后的影响", "判定依据", "备注"])
    w.writerows(rows)
from collections import Counter
print(Counter(r[0] for r in rows), "total", len(rows))
print("written", out)
