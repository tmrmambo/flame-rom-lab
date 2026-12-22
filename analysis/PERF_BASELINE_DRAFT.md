# PERF_BASELINE_DRAFT — 清空性能云控、只保留硬件温度安全线的调查草案

状态：**调查/草案，未执行任何改动**。本文档只做静态分析结论，没有修改固件、没有碰 `keys/`、没有重新打包/刷写。
对应 owner 指令（2026-12-22）：整个"性能云控"要清掉，**除了纯粹防止 CPU/GPU 因过热物理损坏这一条红线，任何时候都不应该有降频**（无论是省电策略、体验调校，还是云端下发的限制）。

参考的既有结论（不重复调查，仅引用）：
- `analysis/DECISIONS.md`（2026-12-03 系列）：Joyose 判定为 DELETE；云端下发总闸 `persist.sys.sc_allow_conn` 已永久锁死为 `false`。
- `reports/V12/report.md`、`reports/V13/report.md`：Joyose 控制逻辑全链路、本地 fallback 资产路径、local performance floor 的既有静态分析（本文档在其基础上，针对"彻底清零非硬件降频"这一新目标做分类和细化）。
- `thermal_out/`：17 个 `thermal-*.conf` 已用 AES-128-CBC（key=IV=`thermalopenssl.h`，由 `ci/thermal_key.py` 暴力枚举破解，`ci/thermal_dec.py` 批量解密，17/17 回填验证一致）解密放在 `thermal_out/plain/`。

---

## 0.1 订正（2026-12-22 下午，owner 质疑后复核）

**owner 指出第1.2节把 `TEMP_STATE`(45/48/51/53°C) 归为"硬件安全线"太保守，复核后确认这个质疑是对的，以下更正第1.2/1.3/2.1节及第6节的分类。**

复核证据：`thermal-normal.conf` 开头的 `[VIRTUAL-SENSOR]` 段显示，`temp_state` 这个节点读的不是任何一个物理温度传感器，而是一个加权合成值：
```
sensors  cpu_therm  quiet_therm  charger-therm  battery
weight   333        236          -151           333
compensation 7884
```
即 `temp_state` = 0.333×CPU温度 + 0.236×"quiet_therm" + (-0.151)×充电口温度 + 0.333×电池温度 + 补偿值。这是一个专门调配出来的"体验/舒适度"合成读数（命名"quiet_therm"、对充电温度做减法补偿，都是典型的"让设备摸起来舒适"配方特征），**不是芯片结温的直接测量**。

真正代表硬件物理极限的，是独立找到的 **TTJ=95°C**（直接读 `/sys/kernel/thermal/ttj`，是芯片结温的真实读数，见1.2节），这和 `TEMP_STATE` 的45-53°C是两套完全不同的东西。此前把两者归为同一类"安全线"的理由（"在所有17个场景里数值都相同"）不成立——**"不随场景变化"只能说明它不是游戏模式/省电模式那种可调体验策略的一部分，不能证明它是硬件要求的安全线**。真正的鉴别标准应该是"测的是不是芯片结温这个物理量"，而不是"是否跨场景一致"。

**更正后的分类**：
- `TEMP_STATE`(45/48/51/53°C) 合成阶梯，连同它驱动的 CPU/GPU 降频效果（第2.1节原描述）、以及第6节确认的"锁60Hz刷新率"效果，**全部改列为 (b) 类"省电/体验调校"，是清理目标**，不再算作(a)类安全线的一部分。
- `TTJ=95°C` 维持在 (a) 类，是目前唯一确认的、直接对应芯片结温物理量的软件安全限制。
- 内核 thermal driver 的 trip point（1.1节，具体度数仍未解出）维持在 (a) 类，这是比 TTJ 更底层、不依赖任何用户态进程的真正硬件极限。
- **(a)类安全线因此收窄为两层**：内核 trip point（最底层，度数未知）+ TTJ=95°C 软限（第二层）。`TEMP_STATE` 阶梯不再在安全线之列，可以和其余(b)类一起被推高/清理，但清理后仍然会被 TTJ=95°C 这一层兜底，不会出现"完全不降频直到物理损坏"的情况。

---

## 0. 结论速览

| 分类 | 数量 | 处置 |
|---|---|---|
| (a) 纯硬件安全保护 | 2 层（内核 trip point + mi_thermald 场景共享的 TEMP_STATE 阶梯 + TTJ 95°C 软限） | **必须保留，不碰** |
| (b) 省电/体验类降频 | 6 个独立触发点 | 清理目标，已给出候选方案 |
| (c) Joyose 本地写死默认值 | 1 个 APK（整包，内含约 10+ 个 cap 相关 key） | 清理目标 = 删除整个包（owner 已定） |

**最重要的判断**：清掉 (b)(c) 之后，(a) 类用的是完全独立的另一套机制（内核 thermal driver 的 trip point，以及 mi_thermald 在所有 17 个场景配置里都相同的 `TEMP_STATE`/`TTJ` 阶梯），不经过 Joyose、不经过 PowerKeeper 的云控/省电开关、也不经过 `framepredict_dynconfig`。删除 Joyose + 清理 PowerKeeper 省电降频 + 清空 framepredict 温度天花板，**不会触及、不会误删这条安全线**。但有两个尚未证实的细节见第4节（内核真实 critical/shutdown trip 点数值未读到；`thermal-*.conf` 之间仍有差异，需要选定一份"去掉保守梯度、只留顶部安全阶梯"的统一模板）。

---

## 1. (a) 纯硬件安全保护 —— 必须保留

### 1.1 内核 thermal driver 的 trip point（最底层，独立于一切用户态服务）
- 实现路径：`/sys/class/thermal/thermal_zone<N>/trip_point_<N>_temp`、`trip_point_<N>_type`，由内核 thermal 驱动直接管理，thermal HAL（`vendor/bin/hw/android.hardware.thermal-service.qti`，219784 字节，已提取于 `thermal_out/bin/bin_hw_android.hardware.thermal-service.qti`）只是读出来转发给 Android `IThermal` AIDL 接口。
- 证据：`thermal_out/thermal_hal.strings.txt` 命中 `/sys/class/thermal/thermal_zone%d/trip_point_%d_temp`、`trip_point_%d_type`、"Trip:"、"high trip:" 等标准 Qualcomm thermal HAL 字符串。
- 触发阈值：**未读到具体数值**。这些数值写在内核 DTS/DTB（thermal zone 节点的 `trips` 子节点）里，本项目当前只提取了 AP 分区的 avb/dtbo 元信息（`bundle/avb/dtbo.txt`），没有解出 dtb 二进制内容，无法静态读出 critical/shutdown 的具体摄氏度。**这是本调查最大的未解决项，见第4节。**
- 为什么这条线独立且安全：这是 Qualcomm 平台标准的 "critical trip → 内核直接触发 cpu hotplug / 强制关机" 机制，不依赖任何 Xiaomi 用户态进程，Joyose/PowerKeeper 完全没有写 `sysfs_thermal` 的权限（见 V12 报告 sepolicy 分析：`joyose_app` 只能读 `sysfs_thermal`，不能写）。删除 Joyose、清理 PowerKeeper 不会影响它。

### 1.2 mi_thermald 的跨场景共享安全阶梯 + TTJ 软限
- 实现路径：原生进程 `mi_thermald`（`/system/vendor/bin/mi_thermald`，由 `thermal_out/conf/init.mi_thermald.rc` 在 `on boot` / `sys.boot_completed` / `on charger` 启动，`seclabel u:r:mi_thermald:s0`），读取 `/vendor/etc/thermal-*.conf`（17 个场景配置，按前台场景切换，已解密見 `thermal_out/plain/`）。
- **关键证据 —— TEMP_STATE 阶梯在全部 17 个场景里数值完全相同**（normal / class0 / camera / mgame / tgame / huanji / nolimits / chg-only 等逐一核对过）：
  ```
  trig  45000  48000  51000  53000   (= 45°C 48°C 51°C 53°C)
  clr   43000  46000  50000  51000
  target 110100000 110100004 112300001 112520001
  ```
  这组阶梯不随场景切换变化，说明它不是"体验调校"，而是 mi_thermald 自己在所有策略之上叠加的一条共享安全底线。
- **TTJ（Thermal Junction，芯片结温）软限 = 95°C**：`mi_thermald` 二进制字符串表命中 `TTJ 95000 95000`、`TTJ %s 95000 95000`、`/sys/kernel/thermal/ttj`、`set_ttj_config`（见 `thermal_out/mi_thermald.strings.txt` 第110/174/196/272/342行）。这是 95°C 结温软保护，典型高通平台用来在到达硬件关机阈值前主动收紧，防止芯片物理损伤。
- `mi_thermald` 加密配置是 AES-128-CBC，key=IV=字符串 `"thermalopenssl.h"`——这只是弱混淆（已被暴力枚举在 7 秒内破解，`thermal_out/key_search.log` 证明 17/17 文件全部验证通过），不是真正的安全屏障；真正的安全屏障是内核 trip point（1.1节），`thermal-*.conf` 里包含的东西本质上是"软件调度参数"，TEMP_STATE/TTJ 这两项之所以划进(a)类，是因为它们在所有场景里保持不变、且直接对应芯片结温保护语义，不是可随意调的体验参数。
- 这一层**必须保留**：不删除 `mi_thermald` 进程、不删除/修改任何 `thermal-*.conf`、不碰 thermal HAL、不碰内核 thermal 驱动。

### 1.3 可以进一步精简吗？
在严格意义上，`mi_thermald` 和它的 17 份场景 conf 里，除了上面这组共享的 `TEMP_STATE`/`TTJ`，其余字段（`SS-CPU0`/`SS-CPU6` 的 CPU 降频曲线、`MONITOR-GPU`、`MONITOR-BACKLIGHT` 等）**各场景数值差异巨大、显然是体验调校**，详见 2.1 节。owner 问"能不能进一步精简到只剩纯粹硬件安全保护"——**技术上可行的方向是**：只保留 1 份把 CPU/GPU/亮度全部降频曲线都推到跟 `nolimits.conf` 一样高的触发点（51°C 起降，比其余场景的 35°C 起降宽松很多），同时保留 `TEMP_STATE`/`TTJ` 不变，让 mi_thermald 全局只用这一份场景（或者让所有 17 份场景的 `SS-CPU*`/`MONITOR-GPU`/`MONITOR-BACKLIGHT` 都统一改成 `nolimits` 的数值）。但这仍然是"软件选择的保守阈值"而不是硬件本身的物理极限，**真正的物理极限在 1.1 节的内核 trip point**，具体数字本次没有读到。所以"精简到只剩硬件安全保护"这个目标，最终要靠：(i) 确认内核 trip point 数值，(ii) 把 mi_thermald 所有场景的降频起点统一拉到接近那个数字。这是待办项，见第4节。

---

## 2. (b) 省电策略 / 体验调校类降频 —— 清理目标

逐项列出触发点、证据位置、是否默认生效。

### 2.1 mi_thermald 场景配置里的"保守阶梯"（35°C 就开始降频）
- 位置：`thermal-normal.conf`、`thermal-class0.conf`、`thermal-chg-only.conf`、`thermal-huanji.conf`、`thermal-camera.conf` 等（除 `thermal-nolimits.conf` 外几乎全部场景）的 `[*-SS-CPU0]` / `[*-SS-CPU6]` 段。
- 证据（以 `thermal-normal.conf` 为例，`thermal_out/plain/thermal-normal.conf`）：
  ```
  trig   35000 37000 39000 41000 43000 45000 46000   (35°C 起步)
  target 1632000 1478400 1286400 1094400 921600 806400 672000  (大核最高频率逐级砍到 672MHz)
  ```
  对比 `thermal-nolimits.conf`：同样的 CPU，**51°C 才开始降**，直接砍到最低档（`672000`/`960000`），中间没有梯度。这证明 35°C 起步的梯度是人为的"体验保守策略"，不是芯片耐受极限。
- 触发条件：mi_thermald 按"当前场景"（normal/class0/camera/mgame/tgame/huanji/...）加载对应 conf；场景由 `/sys/class/thermal/thermal_message/sconfig` 节点决定，PowerKeeper（`com.miui.powerkeeper.statemachine.ThermalSwitchHandler`、`ScenarioManager`）和 Joyose（通过 `control/n.java` 轮询 `thermal_message` 节点，但没有写权限，只读）都会参与切换这个场景。日常（非游戏、非 nolimits）场景几乎总是落在"35°C 就降频"的那组 conf 上。
- 默认是否生效：**是**。`normal`/`class0` 是非游戏时的默认场景，开机即走这组保守曲线。

### 2.2 PowerKeeper `PowerSaveModeHandler` 写 `/sys/powersave/limit_buf`（省电模式限频 70%）
- 位置：`com.miui.powerkeeper.statemachine.PowerSaveModeHandler`（`jadx_src/com.miui.powerkeeper/sources/com/miui/powerkeeper/statemachine/PowerSaveModeHandler.java`）。
- 核心证据（文件内第 430-446 行 `parseSocLimit()`）：
  ```java
  if (this.mDefaultSocLimit == null) {
      this.mDefaultSocLimit = "cpu" + this.mPolicyIndexes.get(0) + " 0";
      for (int i3 = 1; i3 < this.mPolicyIndexes.size(); i3++) {
          this.mDefaultSocLimit += " cpu" + this.mPolicyIndexes.get(i3) + " 70";
      }
  }
  ```
  即：非主频 cluster（通常是大核/超大核）被**写死限制在 70% 最高频率**，写入路径是 `/sys/powersave/limit_buf`（第148行 `PATH_SOC_LIMIT`）。
- 触发条件（`onUpdateConfig()` 第401-428行）：**这是本任务最关键的一个发现** —— 当云端缓存的 `power_save_mode_new` 配置为空字符串时（`sc_allow_conn` 已切断后，缓存永远是空的），代码走的是：
  ```java
  if (string.isEmpty()) {
      this.mPowerLevel = 100111111;
      this.mSocLimit = this.mDefaultSocLimit;   // <- 走本地默认值
      ifShutByCloud(true);                       // <- 反而被"打开"
      ...
  }
  ```
  也就是说，**切断云控之后这个功能不是被关闭，而是 fallback 到本地默认值并保持启用**。真正写入 `/sys/powersave/limit_buf` 还需要 `onPowerModeChange()` 被触发为非 -1（第374-399行）：当系统"省电模式"/"超级省电模式" UI 开关被打开（`mPowerModeSecurity==1` 且 `i2 in {3,4,5}`，对应 `PowerManager` 的省电/超级省电状态）时才会真正写入；用户不开省电模式则不写。
- 影响范围：`DEFAULT_WHITE_SCENARIO_LIST`（game/pubg/nolimits/4k/8k 等）在白名单内会被 `mScenarioSocLimit` 豁免，但该白名单只在云端 JSON 里配置（`parseWhiteConfig`，云端已切断，白名单本身也拿不到，取决于 `mPkgSocLimit`/`mScenarioSocLimit` 是否为空——若云端数据为空，这两个 Map 也是空的，意味着白名单形同虚设，任何场景在省电模式下都会被限频）。
- 默认是否生效：**只有用户手动打开"省电模式"/"超级省电模式"才会写入**，不是开机即生效，但一旦打开，70% 封顶是本地写死的，且云端白名单因为链路已断而失效。

### 2.3 PowerKeeper `power_level` / `powersave_mode` sysfs 写入
- 位置：同一个 `PowerSaveModeHandler.onPowerLevelChange()`（第324-371行），写 `/sys/class/thermal/power_save/powersave_mode` 和 `/sys/class/thermal/power_save/power_level`。
- 说明：这条路径名字挂在 `/sys/class/thermal/` 下但本质是省电模式驱动的频率/调度策略开关，不是温度触发，受同一个 `mFuncSwitch`/`onPowerModeChange` 控制，一并处理。

### 2.4 `framepredict_dynconfig.xml`（25°C 起步的 CPU 频率天花板表）
- 位置：`/system_ext/etc/framepredict_dynconfig.xml`（已读取，`bundle/tree/system_ext/etc/framepredict_dynconfig.xml`）。
- 证据（`<thermal>` 段）：
  ```xml
  <trig temp="25000" big="2600" pri="3000" glv="0">25</trig>
  <trig temp="30000" big="2500" pri="2900" glv="1">30</trig>
  <trig temp="35000" big="2200" pri="2600" glv="2">35</trig>
  <trig temp="40000" big="2000" pri="2200" glv="5">40</trig>
  <trig temp="99000" big="1600" pri="1800" glv="8">99</trig>
  ```
  **25°C（接近常温）就已经把大核频率天花板设到 2600MHz，并随温度逐级下探到 99°C 时的 1600MHz**，这是彻头彻尾的体验/功耗调校表，与硬件安全无关（室温不可能有物理损伤风险）。
  另外 `<default>` 段的 `performance`/`balanced`/`power`/`*_out` 六种模式，**连 "performance" 档也把 `freqbig` 封顶在 2000-2800MHz 这个区间**（并非真正"最高频率不限"）。
- 消费者：由 `/system_ext/xbin/miuibooster` 原生二进制读取（`init.miuibooster.rc` 中 `service miuibooster`），该二进制本身未被本项目解包/提取，**具体怎么消费这份 XML（是否真的限频、还是只是 UI 层的帧率预测算法输入）未经静态验证**，标记为待办（见第4节）。
- 默认是否生效：rc 文件里 `oneshot` 启动，具体触发条件未知（待第4节验证）。

### 2.5 `thermallevel_to_fps.xml`（内核 thermal level 1-10 → 帧率 144/120/90/60）
- 位置：`/vendor/etc/display/thermallevel_to_fps.xml`（高通官方标准组件，版权声明 "Qualcomm Technologies, Inc. 2021"）。
- 证据：
  ```xml
  <ThermalLevelMap level="1" fps="144"/> ... <ThermalLevelMap level="8" fps="60"/>
  ```
- 判断：这个组件把"内核 thermal level"（来自 1.1 节的 trip point 机制）映射成显示刷新率下降，**本质是"响应真实热状态的体验降级"，不是额外发明的限制**，但它仍然会在用户感觉不到"真的要烧穿"的中间 thermal level（1-10 级，不是只有最高级才触发）就开始降帧率。是否该清理，取决于 owner 对"降频"范围的定义是否包含"降刷新率"——**本条列入(b)类但建议单独确认**，因为它不直接限制 CPU/GPU 频率，只是降低画面刷新率（间接降低负载/功耗）。详见第4节的待确认问题。

### 2.6 `persist.sys.computility.cpulevel` / `gpulevel`（已排除，非降频）
- 位置：`/product/etc/build.prop`：`persist.sys.computility.cpulevel=1`、`persist.sys.computility.gpulevel=1`、`persist.sys.computility.version=2025`（`assets_out/props.txt`）。
- 结论（沿用 `reports/V13` 的既有分析，本次复核无异议）：这两个值被 `ComputilityLevelUtils.java`、`SchedBoostService.java` 等消费，实际效果是动画/UI特效/boost持续时间档位（LOW=更长时间的boost，而非更低频率），**没有发现它们直接限制 CPU/GPU 最高频率**。**不计入(b)类清理目标**，但本条判断依赖于静态读码，未做真机验证，若 owner 想彻底保险可以顺手把它们调到 HIGH 档（=5）。

---

## 3. (c) Joyose 本地写死默认值 —— 清理目标

Joyose 已被 owner 判定 DELETE（`analysis/DECISIONS.md` 2026-12-03d）。以下是"为什么即使保留 Joyose 本体也依然有本地离线限制"的证据链，供理解删除的必要性；因为 owner 已决定整包删除，这里不再给"保留+patch"的方案（那是 V12 的 Option B/C，已被 owner 的后续决定取代）。

### 3.1 Joyose 本地离线默认值的来源优先级（`reports/V12` 第4节，已核实逻辑不变）
`f/h.java` 的 `z()` 函数按顺序合并（后面的覆盖前面的同 key）：
1. APK 内置 `assets/default_cloud.json`
2. APK 内置按机型/芯片的 `assets/<model_or_soc>/default_cloud_<...>_stable_global.json`
3. `/odm/etc/default_cloud.json`（文件覆盖，若存在）
4. `/odm/etc/joyose_scene_recognize.json`（最后合并，优先级最高）
5. 云端下发（`sc_allow_conn` 已切断，这一步永远拿不到数据）

即使云端完全断开，第1-2步的 APK 内置默认值依然会被加载并生效 —— **这正是 owner 所说的"出厂写死的本地默认值"**。

### 3.2 本地默认值具体限制了什么（`reports/V12` 第1节 CONFIG LOOKUP / 第2节 LOWER 部分，已核实）
解析器 `e0/z.java` 读出的、与"降频/限制"直接相关的 key（147 个 key 里挑出的降频类）：
- `FPSCap`（第2051行）、`dynamic_targetfps`（2638行）、`dynamicfps_by_battery_T`/`_M`（2644-2647行，电量低时降 FPS）、`dynamic_targetfps_cpufreq`（2656行，按目标帧率反查 CPU 频率表）、`cpu_freq_abnormal_config`（2806行，CPU 异常高频持续 N 次后强制限频）
- `PID_T` / `PID_M`（2669-2672行，按"场景+虚拟温度"查表得出 FPS 上限，`s0/o.java:150-298`）
- `vrs_soc`（1127行，VRS 可变分辨率着色相关开关）
- `powerGpu_enable`（1578行）、`cpuset_enable`（1597行）
- `resolution_tuner_<pkg>` / `dynamic_scale`（`u0/a.java:277,318`、`control/i.java:537-545`，降分辨率）
- GPU 调优开关：`GPUTUNER_SWITCH` / `SUPPORT_UGD` / `VRS_SOC`（写入 `Settings.Global`，读取方未在已解包的 Java 中找到，疑似 native 读取）

这些 key 的具体数值（APK assets 里的 JSON 内容）**本项目未能静态读出**——`apks_out/` 里没有保留 Joyose.apk 原始二进制（只有 manifest 文本 `bundle/manifests/mi_ext/product/app/Joyose/Joyose.apk.txt`），要看到真实的 FPS/温度/分辨率表数值需要重新从固件镜像里解包这个 APK 的 assets。

### 3.3 清理方式 = 整包删除（owner 已拍板，非本次新决策）
删除整个 `com.xiaomi.joyose` 包（APK + 其在 `privapp-permissions`/`sysconfig`/`customized-permissions` 里的条目）。V12 报告已确认：
- system_server 侧所有调用点都是 null-safe（binder 判空或 try/catch），删除不会导致开机崩溃或闪退（`JoyoseManager.java:69-80`、`MiuiDownscaleController.java` 等）。
- 代价：失去游戏加速（perflock/perfhint/glk_* 等"升频"动作）同时也失去上面列的"降频"动作——两者一起消失，净效果是回到"平台默认频率调度"，不再有 Joyose 这一层额外限制，符合 owner "最高频率不降频"的目标。
- 需要配合处理（遗留问题，不在本次调查范围但必须提醒）：Joyose 定义的 14 个 permission，`com.android.mms`、`com.xiaomi.aicr` 等包声明使用过，需要在删除清单里确认这些包本身是否也在删除列表（`DECISIONS.md` 提到 mms/aicr 都在删除列表上，理论上不冲突，但建议最终执行前再核对一次 `analysis/action_list.json`）。

---

## 4. 还没查清楚 / 需要真机验证的点

1. **内核 thermal trip point 的真实数值（critical/shutdown 摄氏度）未读到**。本项目当前提取的 bundle 只有 AVB/DTBO 元信息（`bundle/avb/dtbo.txt`），没有解出 DTB 二进制内容。需要：解包 `dtbo.img`/`boot.img` 里的设备树，或者刷机后用 `cat /sys/class/thermal/thermal_zone*/trip_point_*_temp` 在真机上直接读。这是第1.1节安全线"具体多少度"的唯一缺口。
2. **`thermal-*.conf` 里跨场景一致的 TEMP_STATE 阶梯（45/48/51/53°C）和 TTJ=95°C 软限，是否就是 owner 想要保留的"唯一一条红线"，还是说应该进一步把 SS-CPU0/SS-CPU6 的降频起点也统一推迟到接近 95°C**：本文档第1.3节给了技术方向，但具体推到多少度、要不要保留"分阶段降频"（避免到了临界点直接断崖式砍到最低频而不是线性降），需要 owner 决策 + 真机测试 CPU 在接近 TTJ 时的实际降频行为（当前没有任何一份场景配置测试过"全程不降频直到 90°C+"的真实稳定性）。
3. **`/odm/etc/*.conf` 和 `/odm` 分区内容完全没有解包核实**（V13 报告已指出），`thermal-*.conf` 的优先级关系（`/vendor/etc/` vs `/odm/etc/` vs `/data/vendor/thermal/config/`）需要在真机上用 `cat /data/vendor/thermal/thermal-global-mode` 和 `cat /data/vendor/thermal/last_thermal.dump` 核实当前实际生效的是哪一份。
4. **`miuibooster` 原生二进制（`/system_ext/xbin/miuibooster`）未被解包分析**，`framepredict_dynconfig.xml` 的 `<thermal>` 温度天花板表具体怎么被消费（是真的做 `cpufreq` 限频，还是只是给某种"帧率预测"算法的输入参考值）未经代码级验证，只能从 XML 本身的语义（字段名 `freqbig`/`freqpri`/`glv`）推断。若要彻底确认，需要：(a) 从固件里 pull 出 `miuibooster` 二进制做静态分析，或 (b) 真机上把这份 XML 清空/改成"不限制"后跑 `cat /sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq` 在 25-40°C 室温下观察频率是否仍被人为压低。
5. **`thermallevel_to_fps.xml` 是否要列入清理范围**：它是"温度→降刷新率"的标准高通映射，和 owner "不应该有任何降频"的表述字面上说的是"频率"，这个文件管的是"帧率"（间接降低负载）。建议明确询问 owner：降刷新率算不算在清理范围内？本文档暂时列为(b)类但标注为"可能需要排除"。
6. **PowerSaveModeHandler 的 `mPkgSocLimit`/`mScenarioSocLimit`（场景白名单）在云端数据为空时具体是否真的是空 Map**：3.2节/2.2节推断云端链路断开后白名单失效，但 `SimpleSettings.Misc.getString(..., CONTENT_KEY, "")` 读到的是本地 Settings 缓存（可能在断网前已经写入过一份云端值并留存在 `/data` 里），需要在真机上 `settings get system power_save_mode_new` 实际核对，不能完全排除残留配置生效的可能。
7. **Joyose APK 的 assets（`default_cloud*.json`、`joyose_scene_recognize.json`）具体数值未解包**，已知 key 名称（3.2节）但不知道具体 FPS/温度/分辨率表的数字，因为 owner 已决定整包删除，这个缺口对最终方案不影响，仅供记录。
8. **PowerKeeper 的电量相关降频阈值**（如 `getKilledBatteryTemp()`、`getKillSomeProsBatTemp()`、`getKillAllProsBatTemp()` 等在 `ThermalManager.java` 里出现的方法，默认值从 `KEY_TEMP_THRESHOLD*` 系列 Settings 读取，默认 47/52/60°C，详见 `ThermalManager.java:3455-3459`）**这次只读到默认阈值数字，没有完整追踪这些阈值具体驱动"杀后台进程"还是"降频"**——目前看到的代码路径（`stricterKillProcessForPkg`、`ProcessManager.kill`）是杀前台/后台进程，不是降 CPU 频率，暂不计入(b)类，但建议下一轮确认这条链路和降频类完全无关。

---

## 5. 待 owner 审阅的清理方案汇总（均未执行）

| # | 触发点 | 建议方案 | 方式 |
|---|---|---|---|
| 1 | mi_thermald 场景 conf 里 35°C 起步的 CPU/GPU/亮度降频曲线（2.1节） | 把所有 17 份场景的 `SS-CPU0`/`SS-CPU6`/`MONITOR-GPU`/`MONITOR-BACKLIGHT` 触发点统一替换为 `thermal-nolimits.conf` 的数值（或更保守地，推到接近 TTJ=95°C 的一个新阈值），保留 `TEMP_STATE`/`TTJ` 字段不变 | 编辑解密后的 `thermal_out/plain/thermal-*.conf`，重新用 `ci/thermal_enc.py` 加密回 AES-128-CBC 格式写回 `/vendor/etc/`；**风险**：直接动了之前 DECISIONS.md 里标注"不经 owner 审阅不得修改"的文件，本草案只给方案不执行 |
| 2 | PowerKeeper `PowerSaveModeHandler` 本地默认 70% 限频（2.2/2.3节） | 优先方案：smali 层面让 `onUpdateConfig()` 的 `string.isEmpty()` 分支里 `ifShutByCloud(true)` 改成 `ifShutByCloud(false)`（即云端数据为空时直接关闭整个 handler，不再 fallback 到本地默认限频），参照 `ci/patch_apk.py` 既有打包能力对 `com.miui.powerkeeper` 做 smali patch。备选方案：保留 handler 但把 `mDefaultSocLimit` 的 `"70"` 直接改成 `"100"`（不限制） | smali 方法体替换（PATCH A/B，参照 `analysis/patches/com.miui.powerkeeper.json` 现有 patch spec 格式扩展） |
| 3 | `framepredict_dynconfig.xml` 25°C 起步的频率天花板（2.4节） | 把 `<thermal>` 段所有 `<trig>` 的 `big`/`pri` 值统一改成最高档位数值（比如 `big=3000 pri=3000` 或干脆删掉低温档只留 99°C 那档的宽松值），`<default>` 里 `performance` 模式同理拉满 | 直接编辑 XML 系统文件（`/system_ext/etc/framepredict_dynconfig.xml`），不涉及签名/APK，属于低风险改动类型，但需要先确认 miuibooster 二进制的消费逻辑（见第4节第4点），避免清空后 miuibooster 读到异常值而拒绝工作或回退到更保守的内置默认值 |
| 4 | `thermallevel_to_fps.xml` 分级降帧率（2.5节，待owner确认是否属于清理范围） | 若 owner 确认也要清理：把 level 1-10 全部映射成同一个高帧率值（如 144），只保留内核真正到达危险温度后的强制降频（由 1.1 节的 trip point 机制接管，不依赖这个映射表） | 直接编辑 XML（`/vendor/etc/display/thermallevel_to_fps.xml`） |
| 5 | Joyose 整包（3节） | 整包删除（含 privapp-permissions / sysconfig / customized-permissions 条目） | 沿用项目现有 DELETE 流程（owner 已拍板，不需要新增 patch spec） |
| 6 | `computility.cpulevel`/`gpulevel`（2.6节，确认非降频但可顺手优化） | 可选：`build.prop` 里把 `cpulevel`/`gpulevel` 从 1 改成 5（HIGH），非必须 | `product/etc/build.prop` 文本编辑 |

以上全部方案均为**候选**，本次任务未执行、未修改任何文件、未触碰 `keys/` 目录。执行前建议的验证顺序：先单独做 #5（Joyose 删除，风险最低、owner已决策），再做 #2（PowerKeeper smali patch，有既有 patch_apk.py 工具链和 json spec 格式可以遵循），再做 #3/#4（直接改 XML，风险低但要先解决第4节第4点的 miuibooster 疑问），最后才碰 #1（thermal-*.conf，风险最高，直接关系到 1.1/1.2 节的安全线，必须先解决第4节第1/2点——内核 trip point 真实数值——再决定要推到多少度）。

---

## 6. 刷新率限制链条 + 充电功率排查（补充调查）

状态：**补充调查，仍是静态分析，未执行任何改动**。本节追加在原有章节之后，1-5节内容未改动。

### 6.1 任务来源

沿着 `DisplayFrameSetting.java`（`jadx_src/com.miui.powerkeeper/sources/com/miui/powerkeeper/statemachine/DisplayFrameSetting.java`，6640行，PowerKeeper 里管刷新率的最大一个类）里的 `setScreenEffect(int i2, int i3)` / `onHighFpsSendNotify()` / `highrefreshrate.db` 这几条线索，往回追刷新率限制的完整触发链条；同时排查固件里有没有独立于温度安全线之外的充电功率/充电速度限制。

---

### 6.2 刷新率(高刷)限制触发链条——结论：**和 1.2 节硬件安全阶梯是同一条线，不是独立判断**

#### 6.2.1 `setScreenEffect(i2, i3)` 写 `thermal_limit_refresh_rate` 的唯一调用方

- 位置：`DisplayFrameSetting.java:6593-6598`
  ```java
  public void setScreenEffect(int i2, int i3) {
      if (this.FPS_SWITCH_DEFAULT && this.FPS_SWITCH_THERMAL && i3 == 253) {
          Settings.System.putInt(this.mContext.getContentResolver(), "thermal_limit_refresh_rate", i2);
      }
      DisplayFeatureManager.getInstance().setScreenEffect(24, i2, i3);
  }
  ```
- 全项目搜索 `dFSInstance.setScreenEffect(` / `DisplayFrameSetting.getDFSInstance().setScreenEffect(` 的调用点，**唯一命中**在 `com/miui/powerkeeper/feedbackcontrol/ThermalManager.java:3218-3225`：
  ```java
  private static final int THERMAL = 253;   // ThermalManager.java:174
  ...
  public void displayControl(int i2) {
      DisplayFrameSetting dFSInstance;
      if (i2 == this.fpsLast || this.mDisplayFeatureManager == null || (dFSInstance = DisplayFrameSetting.getDFSInstance()) == null) {
          return;
      }
      dFSInstance.setScreenEffect(i2, THERMAL);   // i3 = 253，与 DisplayFrameSetting.COOKIE_THERMAL 的值一致
      this.fpsLast = i2;
  }
  ```
  即：`i3 == 253` 这个"场景码"不是别的，就是 `ThermalManager` 内部常量 `THERMAL = 253`（`DisplayFrameSetting.java:532` 也把自己的 `COOKIE_THERMAL` 定义为同一个值 253），**代表"这次刷新率变更的触发原因是温度"**，和云控、省电模式、Joyose 都无关——调用方只有 `ThermalManager.displayControl()` 这一处。

#### 6.2.2 `displayControl(i2)` 的输入码来自哪——解码 `mTempStateNow`

- `ThermalManager.java:3195-3214`（`controlSystemResNewDialog()`）：
  ```java
  int displayCtrlCode = getDisplayCtrlCode();
  ...
  if (displayCtrlCode == 6) displayControl(120);
  else if (displayCtrlCode == 5) displayControl(90);   // 部分机型特判 60
  else if (displayCtrlCode == 1) displayControl(60);
  else if (displayCtrlCode == 2) displayControl(50);
  else if (displayCtrlCode == 3) displayControl(48);
  else if (displayCtrlCode == 4) displayControl(30);
  else if (displayCtrlCode == 0) displayControl(0);    // 0 = 不限制
  ```
  常量表（`ThermalManager.java:146-152`）：`TEMP_DISPLAY_CTRL_120HZ=6`、`_90HZ=5`、`_48HZ=3`、`_50HZ=2`、`_60HZ=1`、`_30HZ=4`、`TEMP_DP_SIZE=10000000`。
  `getDisplayCtrlCode()`（`ThermalManager.java:3303-3305`）：`return (this.mTempStateNow / TEMP_DP_SIZE) % 10;` —— 从一个复合十进制编码里按位取出"display控制位"。
- `mTempStateNow` 的唯一赋值来源（`ThermalManager.java:2807-2819`，`updateTempState()`）：
  ```java
  private static final String TEMP_STATE_FILE = "/sys/class/thermal/thermal_message/temp_state";
  ...
  FileInputStream fileInputStream2 = new FileInputStream(new File(TEMP_STATE_FILE));
  int i3 = Integer.parseInt(new String(readInputStream(fileInputStream2)).trim());
  this.mTempStateNow = i3;
  ```
  这个文件由 `TempStateListener`（继承 `FileObserver`，`ThermalManager.java:925-938`）监听变化，**PowerKeeper 只读/监听这个 sysfs 节点，自己不写**。

#### 6.2.3 `/sys/class/thermal/thermal_message/temp_state` 是 mi_thermald 写的，阈值是 1.2 节同一组共享阶梯

- `thermal_out/conf/init.mi_thermald.rc` 明确对这个节点做权限设置（`chmod 0666 /sys/class/thermal/thermal_message/temp_state`、`chown system system ...`），且**17 份场景 conf 里每一份都有一个 `[*-MONITOR-TEMP_STATE]` 段、`device temp_state`**——这证明该节点是 mi_thermald 自己算出来并写入的输出节点,PowerKeeper 是下游消费者,不是触发方。
- 用 `thermal-normal.conf`（`thermal_out/plain/thermal-normal.conf:59-66`）核对：
  ```
  [MONITOR-TEMP_STATE]
  algo_type monitor
  sensor    VIRTUAL-SENSOR
  device    temp_state
  polling   2000
  trig   45000  48000  51000  53000
  clr    43000  46000  50000  51000
  target 110100000 110100004 112300001 112520001
  ```
  这组 `trig`（45/48/51/53°C）、`clr`（43/46/50/51°C）**和草案 1.2 节给出的"跨场景共享安全阶梯"数值完全一致**。把 `target` 值按 `ThermalManager` 的位权重解码（`TEMP_DP_SIZE=10,000,000`）：

  | 温度档 | target 值 | 解码出的 displayCtrlCode | 对应刷新率 |
  |---|---|---|---|
  | 45°C | 110100000 | 1 | 60Hz |
  | 48°C | 110100004 | 1 | 60Hz |
  | 51°C | 112300001 | 1 | 60Hz |
  | 53°C | 112520001 | 1 | 60Hz |

  即：**从 45°C 这一档起，四个温度档全部把刷新率钉死在 60Hz（没有先降到90再降到60的渐进分级）**。`thermal-nolimits.conf`（游戏/nolimits场景，`thermal_out/plain/thermal-nolimits.conf:46-53`）只有 51°C/53°C 两档（没有45/48°C两档），但解码出的 displayCtrlCode 同样是 1（锁60Hz）——说明**不论普通场景还是游戏/nolimits场景，一旦进入 mi_thermald 共享温度阶梯，高刷一定被锁60Hz，触发温度不是独立判断，而是复用 1.2 节的同一组硬件安全阈值**（nolimits场景只是把起始温度从45°C推迟到51°C，属于已在2.1节讨论过的"体验调校差异"，不是刷新率特有的另一套判断）。
- `onHighFpsSendNotify()`（`DisplayFrameSetting.java:2310-2322`）检查 `thermal_limit_refresh_rate==60` 只是用来决定"要不要给优酷App弹高帧率提示通知"的UI层判断，是这条链路的**消费端**，不是额外的触发点。

#### 6.2.4 `highrefreshrate.db` 白名单机制——结论：出厂默认**不是**限制，是黑名单且表是空的

- `HighRefreshRateHelper`（`jadx_src/.../provider/HighRefreshRateHelper.java`）建表语句：`CREATE TABLE IF NOT EXISTS highRefreshRateTable ( _id INTEGER PRIMARY KEY AUTOINCREMENT, package_name TEXT NOT NULL )`——只存包名，没有存具体帧率档位。
- 消费方在 `DisplayFrameSetting.parseTopDefineAppFromDb()`（`DisplayFrameSetting.java:4040-4171`）：这张表存的是**用户/系统主动为某个App切到自定义60Hz时写入的记录**（`this.mCustomApps.put(pkg, 60)`），配合 `mIsCustomFpsSwitch`/`is_update_database_top` 使用，和"开机默认限不限高刷"无关。
- 真正决定"没有名单数据时，默认给高刷还是锁60Hz"的是 `mIsWhitelistPolicy` / `mIsWhiteFpsList` 这两个布尔量：
  - 初始默认值均为 `false`（`DisplayFrameSetting.java:627,631`），对应字符串 policy 的默认值是 `"blacklist"`（第4153行：`jSONObject.optString(POLICY_ITEM, "blacklist")`）。
  - 云端数据为空（`sc_allow_conn` 已切断后必然为空）时走 `mIsWhitelistPolicy==false` 分支（第4140-4147行）：
    ```java
    integer = FeatureParser.getInteger("defaultFps", 60);   // flame.xml: defaultFps=60
    this.mDefaultFps = integer;
    if (integer == 60) {
        this.mDefaultFps = Utils.getArrayMaxMember(supportFps, integer);  // 取屏幕支持的最大刷新率，不是真用60
    }
    ```
    `Utils.getArrayMaxMember(int[] iArr, int i2)`（`utils/Utils.java:209-220`）逻辑是"数组非空则返回数组最大值，否则返回传入的默认值"——**不是"取60和数组最大值里的较大者"，是直接取屏幕支持的最高刷新率**。`flame.xml`（`bundle/tree/product/etc/device_features/flame.xml:393`）确认 `defaultFps=60` 只是"没有名单数据时的兜底字符串"，实际落地值被 `getArrayMaxMember` 覆盖成屏幕硬件最高支持帧率。
  - 结论：**`highrefreshrate.db`/云端名单为空（出厂状态）时，默认策略是黑名单模式 + 默认帧率=屏幕最高刷新率，即普通App默认可以用满高刷，不在名单里不会被限制**。只有被云端/用户名单点名的App（`list60`/`list60_game` 等）才会被钉在60Hz；只有当云端把 policy 切成 `"whitelist"` 时才会反过来变成"默认60Hz，只有名单App能高刷"（但 `sc_allow_conn` 已锁死，云端数据永远为空，这个 whitelist 分支不可能被触发）。
  - **这个机制本身不算默认限制**，但它是云控驱动的（`mCloudObserver`/`CLOUD_FPS_SMART_GROUP`/`CLOUD_FPS_DEFINE_GROUP`），一旦 `sc_allow_conn` 这个总闸哪天被重新打开（不在本次任务范围，仅提示风险点），云端可以重新下发名单把特定App限到60/90Hz——这属于云控范畴，和 Joyose 的云端下发总闸是同一个阀门。

#### 6.2.5 `is_smart_fps`（智能刷新率）——本机型默认**开启**，但判断依据是"应用名单"不是"静止画面/温度"

- `flame.xml`（`bundle/tree/product/etc/device_features/flame.xml:94`）：`<bool name="support_smart_fps">true</bool>` —— **本机型(flame)支持且默认启用智能FPS这个 feature flag**。
- 初始化逻辑（`DisplayFrameSetting.java:3518-3526`）：
  ```java
  if (FeatureParser.getBoolean("support_smart_fps", false) && Settings.System.getInt(this.mContext.getContentResolver(), "is_smart_fps", 1) == 1) {
      this.mTopApps = this.mTopSmartApps;
      mIsSmart = true;
  } else {
      mIsSmart = false;
      setFpsList();
  }
  ```
  `support_smart_fps=true` 且 `is_smart_fps` 的 Settings 默认值取 1（开）→ `mIsSmart=true` 在本机型是出厂默认状态。
- 但"智能"的含义经代码核实后，是**按应用名单(`mTopSmartApps`，内容来自 `fps_smart_group` 云端/本地JSON的 `list60`/`list90`/`list120` 字段，结构和 6.2.4 的黑名单一致)查表决定某个App该用多高帧率**，不是"检测画面是否静止/实时温度来决定要不要降帧率"。没有在 `DisplayFrameSetting.java` 或 `ThermalManager.java` 里找到"静止画面检测"或"除温度/应用名单外的额外省电降刷新率判断"的代码路径。
  - 需要指出一个**未完全证实的残留疑点**（供owner知悉，不影响主结论）：`mTopSmartApps` 的 JSON 数据源同样走 `mCloudObserver`/本地 `SimpleSettings.Misc` 缓存，若设备曾经联网过、云端历史上发过一份"智能FPS名单"并缓存在本地 `/data` 里，这份残留缓存可能仍包含"部分App默认限60Hz"的名单项——和2.2节/3.2节/第4节第6点提到的"本地残留配置"是同一类风险，需要真机 `settings get system fps_smart_group`（或等价内容提供方）核实是否有残留值，静态分析无法排除。

#### 6.2.6 任务1结论：触发点 + 证据 + 建议清理方案（格式比照2.1-2.6节）

| 触发点 | 分类 | 证据 | 位置 | 默认是否生效 | 建议 |
|---|---|---|---|---|---|
| `ThermalManager.displayControl()` → `setScreenEffect(i2,253)` → `thermal_limit_refresh_rate`，源头是 mi_thermald 写的 `temp_state` 节点，阈值=45/48/51/53°C（与1.2节硬件安全阶梯完全相同） | **(a) 硬件安全线，保留** | 6.2.2/6.2.3节的调用链+conf数值解码 | `ThermalManager.java:3195-3225`、`init.mi_thermald.rc`、`thermal-*.conf`的`[*-MONITOR-TEMP_STATE]`段 | 是，开机即生效 | **不清理**。这是1.2节安全线的一个消费端（降刷新率是mi_thermald共享阶梯众多动作之一，和降CPU/GPU频率、降背光等属于同一次温度响应），清理Joyose/PowerKeeper省电降频不会误伤它；若owner后续决定把1.2节阶梯整体往95°C TTJ推迟（草案1.3/4.2节的待办），这条刷新率锁定会跟着自动推迟，不需要单独处理 |
| `highrefreshrate.db` + `mIsWhitelistPolicy`/云端`fps_group`/`fps_smart_group`名单 | **(b) 云控/体验类，出厂默认未生效，但机制本身依附于云控** | 6.2.4节`parseTopDefineAppFromDb()`代码+`flame.xml`的`defaultFps=60`+`getArrayMaxMember`逻辑 | `DisplayFrameSetting.java:4040-4171`、`HighRefreshRateHelper.java` | **否**（出厂db为空+云端断链→默认不限制，走屏幕最高刷新率） | 不是当前需要清理的对象（出厂没有限制效果），但若 `sc_allow_conn` 以后被重新打开，这里是云端可以重新下发限刷名单的入口，建议和Joyose云控总闸一起在文档中标记为"同一类风险点，长期监控" |
| `is_smart_fps`（智能刷新率） | **(b) 省电/体验类，默认开启，建议清理** | 6.2.5节`flame.xml`的`support_smart_fps=true`+初始化逻辑 | `DisplayFrameSetting.java:3518-3526`、`flame.xml:94` | **是**，本机型出厂默认 `mIsSmart=true` | **建议清理**：把 `is_smart_fps` 的 Settings 默认值改为0（或者在初始化逻辑里把 `FeatureParser.getBoolean("support_smart_fps", false)` 这一条件恒置false），让 `mIsSmart` 恒为 `false`，强制走 `setFpsList()`（`mTopDefineApps`，即6.2.4的黑名单分支，默认=屏幕最高刷新率，没有额外按应用查表降档的行为）。这样处理之后高刷只会被6.2.3节的温度安全线和用户手动选择的`user_refresh_rate`影响，不再有"按应用名单智能调整"这一层云控相关的额外变量。注意：这条本身在当前（云端断链）状态下大概率等价于黑名单分支（因为名单同样为空），但只要`support_smart_fps`这个开关还在，就存在"云端一旦恢复连接即可按应用名单重新引入限制"的隐患，属于主动清理项而非紧急项 |
| `onHighFpsSendNotify()` 里的 `thermal_limit_refresh_rate==60` 判断 | 非限制点，是UI通知消费端 | 6.2.3节末尾 | `DisplayFrameSetting.java:2310-2322` | — | 不需要处理，只是弹通知逻辑，删不删不影响实际限频 |

**任务1总结论**：刷新率限制链条上，唯一一条"开机默认生效、且确实会把屏幕锁到60Hz"的路径（6.2.2/6.2.3节），和1.2节mi_thermald的硬件安全阶梯共用同一个触发源（`temp_state`节点、45/48/51/53°C阈值），**不是独立或更保守的判断**，属于(a)类硬件安全线的一部分，不应清理。`highrefreshrate.db`本身出厂为空、不构成默认限制。`is_smart_fps`智能刷新率本机型默认开启，虽然目前（云端断链）实际效果等价于不限制，但其"按应用名单动态调整帧率"的机制依附于云控体系，建议按(b)类一并清理（关闭开关），以彻底消除"云端一旦恢复连接就能重新引入限刷名单"的隐患，与owner"任何时候都不应有非硬件安全降频"的目标保持一致。

---

### 6.3 充电功率/充电速度限制排查——结论：**已排查，未发现独立于温度安全线之外的限制证据**

#### 6.3.1 排查方法与范围边界

- 检查了 `analysis/binstr_list.txt`（之前跑过完整strings分析的20个原生二进制清单）、`binstr_out/bin_dirs_ls.txt`（`system_ext/bin`、`system_ext/xbin`、`system/system/xbin`、`vendor/bin`、`odm/bin`、`product/bin`、`mi_ext/product/bin` 这7个目录的非递归 `ls -l` 快照）、`bundle/filelists/*.tsv`（各分区完整文件清单，含文件名/大小/selinux标签/哈希，但不含文件内容）、`bundle/tree/`（已解包还原的可读文件树）、`bundle/meta/elf_endpoints.jsonl`（ELF网络端点/host/tracker扫描结果）。
- **明确的盲区（已查清但内容仍未解包）**：
  - `vendor/bin/hw/`、`odm/bin/hw/`、`system_ext/bin/hw/` 这三个HAL可执行文件目录，在 `bin_dirs_ls.txt` 里只显示为目录条目本身（`drwxr-x--x+ ... hw`），从未被展开列出内容，也没有在 `bundle/tree/` 下找到对应的 `hw/` 子目录——**这些目录下的二进制从未被提取或做过strings分析**。
  - `/vendor/bin/hw/vendor.xiaomi.hardware.micharge-service`（103256字节，`u:object_r:hal_micharge_default_exec:s0`，AIDL接口 `vendor.xiaomi.hardware.micharge.IMiCharge`）——**这正是题目要找的"独立于mi_thermald/PowerKeeper之外的专有充电HAL守护进程"**，但其二进制本身未被提取，无法做strings分析。唯一已有记录（`analysis/ledger_merged.csv` A6-036~039，`ci/q_elf.py`跑`bundle/meta/elf_endpoints.jsonl`的结果）只说"micharge ELF has string ro.miui.region only"——**这条结论来自网络端点扫描脚本（只找URL/host/tracker关键词），不是针对"限制充电功率"类关键词的专门字符串审查**，不能当作"已证明无限制"的证据，只能证明"没有发现它联网上报"。
  - 同理未提取的还有：`/vendor/bin/hw/android.hardware.health-service.qti`（237872字节）、`/vendor/bin/hw/android.hardware.usb-service.qti`（169800字节）、`/vendor/bin/hw/android.hardware.usb.gadget-service.qti`（103424字节，USB Gadget/PD相关）——这几个是标准高通HAL，理论上风险低于小米专有的micharge，但同样未做字符串分析。
  - `/vendor/lib/modules/qti_battery_charger_main.ko`（121816字节，内核模块）、`/vendor/lib/modules/charger-ulog-glink.ko`——高通充电内核驱动模块，完全未提取、未做任何分析。
  - `/vendor/etc/charger_diag.cfg`（224字节，小文件）——未读取内容。
  - `vendor.xiaomi.hardware.micharge` 的 AIDL `.aidl` 接口源文件（能看到的方法名只有通过 `com.android.camera` app 侧 `Class.forName("miui.util.IMiCharge")` 反射调用露出的 `getTypeCCommonInfo`/`setTypeCCommonInfo` 两个方法，用途是读取Type-C配件/手柄信息，和充电功率无关；`IMiCharge` 完整的方法表未知）。
- **已查清、确认是温度监控/只读诊断、不构成独立限制的部分**：
  - `vendor/bin/hypsys_vendor`（`binstr_out/s/vendor_bin_hypsys_vendor.strings.txt`，已完整strings分析）：内含 `HypSys-ChargerLoggerModule`，读取 `/sys/class/power_supply/battery/charge_control_limit`、`/sys/class/qcom-battery/pd_verifed`、`/sys/class/qcom-battery/typec_mode` 等节点并写入日志CSV（`/data/vendor/bsplog/charge/charge_logger/`），字符串表里只有"Open/Write/Read error"等日志动词，**没有发现任何"set/limit/cap充电功率"的主动写入证据**，判定为纯诊断/黑盒日志采集模块。
  - `vendor/bin/charge_logger`（`u:object_r:charge_logger_exec:s0`）、`/system/bin/charger`（断电充电动画UI，`u:object_r:charger_exec:s0`）——按文件名和selinux标签判断分别是日志采集和开机充电动画，均为标准AOSP/高通组件，非限制逻辑（未展开strings，但功能定位从文件名和已知Android组件惯例可以确认，与温度/功率限制无关）。
  - `vendor/etc/battery_info.xml`（已读取全文，见6.3.2）——纯"字段名→sysfs路径"只读映射表，供诊断工具展示电池/USB状态用，没有任何限制阈值或写入逻辑。
  - `mi_thermald` 的 `thermal-chg-only.conf` 场景（充电专属温度场景，`sensors cpu_therm quiet_therm charger-therm battery`）——已在草案1.2节纳入硬件安全线范畴，是温度监控性质，不是独立的充电功率限制。

#### 6.3.2 `charge_control_limit` 节点被谁读取——确认只读不写

- `/sys/class/power_supply/battery/charge_control_limit` 这个 sysfs 节点在项目里被两处引用：
  - `vendor/bin/hypsys_vendor` 字符串表里作为 `thermal_level` 字段名对应的路径（只读，写入日志）。
  - `vendor/etc/battery_info.xml` 里作为 `MB_08` 字段对应的路径（只读，供诊断展示）。
  这个节点本身在标准高通/Linux电池驱动里是一个可读写的"电池健康充电上限"接口（常见于"80%充电保护"类功能），但**本项目目前找到的两个引用都只是读取展示/记录日志，没有找到任何写入这个节点的代码路径**（无论是Java层还是已分析的native字符串）。不能排除有别的、尚未提取的组件（最可能是6.3.1列出的`micharge-service`或`qti_battery_charger_main.ko`）会写入它，但**现有证据范围内没有发现写入行为**。

#### 6.3.3 任务2结论：触发点 + 证据 + 建议清理方案

| 触发点 | 证据 | 位置 | 默认是否生效 | 建议清理方案 |
|---|---|---|---|---|
| 已排查范围内（mi_thermald温度场景、hypsys_vendor诊断日志、battery_info.xml只读映射、charge_logger/charger标准组件） | 6.3.1/6.3.2节逐项列出 | 见上 | 不构成独立限制——所有命中的充电相关逻辑要么是温度监控（已归入1.2节硬件安全线），要么是只读诊断/日志 | **无需清理**，这部分已确认与"软性省电限充"无关 |
| **未排查范围**：`vendor/bin/hw/vendor.xiaomi.hardware.micharge-service`（小米专有充电HAL，IMiCharge接口）、`android.hardware.health-service.qti`、`android.hardware.usb(.gadget)-service.qti`、`qti_battery_charger_main.ko`、`charger_diag.cfg` | 6.3.1节"明确的盲区"列出的文件名/大小/selinux标签，均来自`bundle/filelists/vendor.tsv`，但二进制内容从未提取 | `/vendor/bin/hw/`、`/vendor/lib/modules/`、`/vendor/etc/` | **未知——本次调查明确排查但未能下结论**，不是"确认没有限制"，而是"现有素材覆盖不到" | 若owner要彻底排除"独立于温度安全线之外的充电功率/电池健康软性限制"的可能性，下一步需要：(a) 从固件镜像里把 `vendor/bin/hw/`、`vendor/lib/modules/` 实际的二进制内容解包出来（当前`bundle/tree/`没有保留这些文件，需要回到原始镜像重新提取vendor分区），(b) 对 `vendor.xiaomi.hardware.micharge-service`、`android.hardware.usb(.gadget)-service.qti`、`qti_battery_charger_main.ko` 做完整 strings 分析并专门搜索"limit/cap/80%/health/protect/current_max/voltage_max"等充电限制类关键词（而不是像`q_elf.py`那样只找URL/host），(c) 若条件允许，真机上 `cat /sys/class/power_supply/battery/charge_control_limit` 在不同充电场景下观察该值是否被动态改写 |

**任务2总结论**：在本项目已解包、已做过strings分析的全部范围内（`mi_thermald`温度场景、`hypsys_vendor`诊断模块、`battery_info.xml`只读映射、`charger`/`charge_logger`标准组件），**没有发现独立于温度安全线之外的充电功率/充电速度限制证据**，目前能查到的充电相关逻辑确实全部是温度监控性质，与草案1.2节的结论一致。但这个"未发现"是有明确边界的——**`vendor/bin/hw/`下的小米专有充电HAL（`micharge-service`）、标准USB/health HAL、以及内核充电驱动模块（`qti_battery_charger_main.ko`）这三类最可能携带"软性充电限制"（如电池健康80%上限之类）的二进制，整个项目历史上从未被提取和做过字符串分析**，之前"micharge ELF has string ro.miui.region only"的记录只是网络端点扫描的副产品，不能当作对充电限制问题的有效排查。因此本节的结论是"**已排查但未发现**"，不是"**已证明不存在**"，建议作为独立待办项列入第4节的后续验证清单。
