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

**最重要的判断**：清掉 (b)(c) 之后，(a) 类用的是完全独立的另一套机制（内核 thermal driver 的 trip point，以及 mi_thermald 在所有 17 个场景配置里都相同的 `TEMP_STATE`/`TTJ` 阶梯），不经过 Joyose、不经过 PowerKeeper 的云控/省电开关、也不经过 `framepredict_dynconfig`。删除 Joyose + 清理 PowerKeeper 省电降频 + 清空 framepredict 温度天花板，**不会触及、不会误删这条安全线**。**内核真实 trip point 数值已于2026-12-22确认（见第7.A节）**：GPU/NPU 的 `tj_cfg`/`junction-config`=95°C passive（与 TTJ 软限数值重合），CPU/GPU/NPU/Modem 共有的 `hot`=115°C，PMIC 温度区（`pm6450_tz` 等）的 `critical`=145°C 是目前读到的最高硬件判据；`thermal-*.conf` 之间仍有差异，需要选定一份"去掉保守梯度、只留顶部安全阶梯"的统一模板，见第4节。

---

## 1. (a) 纯硬件安全保护 —— 必须保留

### 1.1 内核 thermal driver 的 trip point（最底层，独立于一切用户态服务）
- 实现路径：`/sys/class/thermal/thermal_zone<N>/trip_point_<N>_temp`、`trip_point_<N>_type`，由内核 thermal 驱动直接管理，thermal HAL（`vendor/bin/hw/android.hardware.thermal-service.qti`，219784 字节，已提取于 `thermal_out/bin/bin_hw_android.hardware.thermal-service.qti`）只是读出来转发给 Android `IThermal` AIDL 接口。
- 证据：`thermal_out/thermal_hal.strings.txt` 命中 `/sys/class/thermal/thermal_zone%d/trip_point_%d_temp`、`trip_point_%d_type`、"Trip:"、"high trip:" 等标准 Qualcomm thermal HAL 字符串。
- 触发阈值：**已确认（2026-12-23，见第7.A节）**。15个dts文件（dtbo.img 4个overlay + vendor_boot.img 11个board变体）已用dtc反编译并逐一解析：CPU/GPU/NPU/Modem/DDR/AOSS等核心zone最高只到`hot`=115°C（无critical），GPU/NPU各有一条`tj_cfg`/`junction-config`=95°C passive（与TTJ软限数值重合），CPU次要核心另有110°C的`cpuN-emerg-cfg`；真正带`critical`=145°C的是三个PMIC温度区（`pm6450_tz`/`pm7250b_tz`/`pm8010e_tz`），通过cooling-map控制CPU/GPU的pause。详见第7.A节完整trip point清单。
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

**【2026-12-24 追加，Hex-Rays 反编译结果，详见 `analysis/reports/perf_cleanup/miuibooster_temp_state_findings.md` 第5节】**：TTJ=95°C 软限读的**不是** VIRTUAL-SENSOR 合成值。全部 TTJ 相关字符串的 xref 都落在 `cpu_atc_enable_thread`（0x6bb0），该函数只是把固定字符串 `"TTJ 95000 95000 95000"` **写入**内核节点 `/sys/kernel/thermal/ttj`，真正的温度比较在内核态完成（大概率对应7.A.2节 DTS 查到的 GPU/NPU `tj_cfg`/`junction-config`=95°C passive 这条硬件相关链路），和 `virtual_read_temp`（0xadb8，计算 VIRTUAL-SENSOR 的函数，供 `thermal-*.conf` 各 zone 使用）之间**没有任何调用关系**，是两条独立代码路径、独立的内核节点家族。**结论：把 `thermal-*.conf` 各 zone 的触发点手工设成 "95000" ≠ 对齐 TTJ 的 95°C 硬件判据**——VIRTUAL-SENSOR 的 95000 已经叠加了 +7.884°C 固定补偿和4路传感器加权，和 TTJ 直接写给内核、不含该补偿的 95000 不是同一把尺子，不能简单数值对齐，需真机实测两条链路同一时刻的读数才能换算（本次未做）。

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

1. **内核 thermal trip point 的真实数值 —— 已确认（2026-12-23，见第7.A节）**。`trippoint_charginghal_out/dtb/` 下 dtbo.img 的4个overlay fragment + vendor_boot.img 的11个board变体，共15个dts文件已用dtc反编译并逐一解析。结论：CPU/GPU/NPU/Modem/DDR/AOSS核心zone最高只到`hot`=115°C（无critical trip）；GPU/NPU各有一条`tj_cfg`/`junction-config`=95°C passive，与mi_thermald的TTJ软限数值重合；CPU次要核心另有110°C的`cpuN-emerg-cfg`；真正带`critical`=145°C的是三个PMIC温度区（`pm6450_tz`/`pm7250b_tz`/`pm8010e_tz`），通过cooling-map控制CPU/GPU pause，是目前读到的最高硬件判据。第1.1节安全线"具体多少度"的缺口已解决，完整清单见第7.A节表格。
2. **`thermal-*.conf` 里跨场景一致的 TEMP_STATE 阶梯（45/48/51/53°C）和 TTJ=95°C 软限，是否就是 owner 想要保留的"唯一一条红线"，还是说应该进一步把 SS-CPU0/SS-CPU6 的降频起点也统一推迟到接近 95°C**：本文档第1.3节给了技术方向，但具体推到多少度、要不要保留"分阶段降频"（避免到了临界点直接断崖式砍到最低频而不是线性降），需要 owner 决策 + 真机测试 CPU 在接近 TTJ 时的实际降频行为（当前没有任何一份场景配置测试过"全程不降频直到 90°C+"的真实稳定性）。
   **补充结论（2026-12-24，`bin_mi_thermald` IDA 反编译确证，详见 `analysis/reports/perf_cleanup/miuibooster_temp_state_findings.md` 第1节）**：TEMP_STATE 阶梯绑定的 device 已在二进制层面确证为 `/sys/class/thermal/thermal_message/temp_state`——一个纯 sysfs 状态/分类输出节点（`generic_devices_init`/`generic_set_level`，只做 `write("%d", target)`，没有任何 cpufreq 写入代码），**不是**字符串表里同时出现的 `cpu_limits`/`cpu_nolimit_temp` 所属的那套设备（那是 per-CPU `cpu%d` 设备专用、完全独立的另一组结构体和绑定路径）。即 TEMP_STATE 这条阶梯本身不直接驱动任何 CPU/GPU 降频，只驱动 PowerKeeper 侧的刷新率锁定（已在第6.2.3节确认），与第0.1节/第6.2.6节"TEMP_STATE 应划入(b)类、随(a)类TTJ安全线整体收紧"的结论不冲突，原问题悬而未决的"是否应把SS-CPU0/SS-CPU6起点推迟"这一部分仍待 owner 决策，本条更新只解决了"TEMP_STATE的device是什么"这一个子问题。
   **2026-12-24 补充（二进制级确认，见 `analysis/reports/perf_cleanup/miuibooster_temp_state_findings.md` 第1节）**：之前"TEMP_STATE 的 device 绑定到底是什么、是否间接碰到 CPU/GPU 频率"的疑问已用 IDA 静态分析 `bin_mi_thermald` 的设备注册代码（`generic_devices_init`@0xc1a0、`devices_init`@0xc7e4、`select_device_target`@0xbe3c、`generic_set_level`@0xd458）配合外置配置文件 `thermal_out/conf/thermald-devices.conf` 证实：TEMP_STATE 绑定的是 `name:temp_state path:/sys/class/thermal/thermal_message/temp_state` 这个纯 sysfs 状态输出节点，走通用 `generic_set_level` 回调（只是把数字 write() 进文件，无 cooling_device、无 cpufreq 语义）；SS-CPU0/SS-CPU6 的降频才是走另一套独立设备结构体（`cpu_limits`/`scaling_max_freq`，`thermal_cpu_set_level`@0xdf00 / `std_cpu_set_level`@0xddb0）。这进一步证实 TEMP_STATE 阶梯本身在 mi_thermald 内部不是、也从未是 CPU/GPU 降频通路的一部分（它只喂给 PowerKeeper 的刷新率锁定，见6.2节），**不影响"TTJ=95°C 是唯一硬件红线"这一判断，也不构成需要和 SS-CPU0/SS-CPU6 一起上移的对象**。SS-CPU0/SS-CPU6 降频起点具体要推到多少度，仍待 owner 决策 + 真机验证，本次未解决这部分。
3. **`/odm/etc/*.conf` 和 `/odm` 分区内容完全没有解包核实**（V13 报告已指出），`thermal-*.conf` 的优先级关系（`/vendor/etc/` vs `/odm/etc/` vs `/data/vendor/thermal/config/`）需要在真机上用 `cat /data/vendor/thermal/thermal-global-mode` 和 `cat /data/vendor/thermal/last_thermal.dump` 核实当前实际生效的是哪一份。
4. **`miuibooster` 原生二进制（`/system_ext/xbin/miuibooster`）未被解包分析**，`framepredict_dynconfig.xml` 的 `<thermal>` 温度天花板表具体怎么被消费（是真的做 `cpufreq` 限频，还是只是给某种"帧率预测"算法的输入参考值）未经代码级验证，只能从 XML 本身的语义（字段名 `freqbig`/`freqpri`/`glv`）推断。若要彻底确认，需要：(a) 从固件里 pull 出 `miuibooster` 二进制做静态分析，或 (b) 真机上把这份 XML 清空/改成"不限制"后跑 `cat /sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq` 在 25-40°C 室温下观察频率是否仍被人为压低。
   **补充结论（2026-12-24，`miuibooster` 原生ELF IDA 反编译确证，详见 `analysis/reports/perf_cleanup/miuibooster_temp_state_findings.md` 第2节）**：已确认是 (b)——`framepredict_dynconfig.xml` 的 `big`/`pri`/`glv` 数值只是 `DynamicFrameRescueConfig` 解析出的一张"温度→门槛"参考表，唯一消费点 `FrameRescueCenter::intelligentSchCPUNew`/`intelligentSchGPUNew` 用它和**只读**到的当前 `scaling_max_freq`（`BoostCenter::scalingMaxFreq`，`open(path, O_RDONLY)`，全二进制没有任何写模式打开 cpufreq 文件的代码路径）做比较，决定是否批准一次通过高通闭源 `libqti-perfd-client.so`（perf-lock/perf-hint IPC）发起的临时性能提升(boost)请求——即这张表是"要不要升频"的门槛参考值，不是直接执行的硬限频写入。清空/拉满这张表本身是低风险的（不会误触硬件安全线），但也解除不了其他地方（mi_thermald/kernel cpufreq governor）设下的真实限频，需要配合那些机制一起看效果。另确认 `MiuiBooster.jar`（框架层 Java Binder 客户端桩代码，`ServiceManager.getService("miuiboosterservice")`）只是转发层，不读取/解析这份 XML，真实逻辑都在上面确认的原生 `miuibooster` 守护进程里（详见上述报告第3节）。
   **2026-12-24 补充（已用 IDA 静态分析解决，见 `analysis/reports/perf_cleanup/miuibooster_temp_state_findings.md` 第2节）**：`miuibooster` 二进制已从固件 pull 出分析（`apks_out/apk/system_ext/xbin/miuibooster`）。确认 `<thermal>` 段的 `big`/`pri`/`glv` **不是**硬性 cpufreq 限频写入：`DynamicFrameRescueConfig::parseScheduleInfoNew`（0x42658）把这些值解析进 `ScheduleInfoNew`，唯一消费点 `FrameRescueCenter::intelligentSchCPUNew`（0x39074）只是拿它们当"bigLimit/priLimit"门槛，和 `BoostCenter::scalingMaxFreq`（0x35e34，内部 `open(path, O_RDONLY)`——只读！）读到的当前 `scaling_max_freq` 做比较，用来决定批不批准一次"frame rescue"升频请求；全二进制范围内**没有找到任何以写模式打开 `scaling_max_freq`（或其他 cpufreq 节点）的代码路径**。真正的性能变更动作统一走动态加载的 `libqti-perfd-client.so`（高通 perf-lock/perf-hint 私有 IPC，`BoostCenterQcom::perf_hint_hc`/`perfLockAcquire`），这是请求升频（boost）的通道而非下发限频指令。结论：`framepredict_dynconfig.xml` 的温度天花板表是"要不要批准额外性能提升"的算法输入上限，不是对 CPU/GPU 的主动硬限制；但其效果客观上仍然是"温度越高，App 请求的额外性能提升越容易被拒绝"，所以从 owner"任何非硬件安全线的降频/限制都要清零"的字面标准看，**仍属于(b)类需清理对象**，不是可以直接免检的"无效配置"。另外同时确认 `MiuiBooster.jar`（`system_ext/framework/`）是单纯的 Binder IPC 客户端桩代码（`ServiceManager.getService("miuiboosterservice")`），本身不读写任何 sysfs/XML，是给其他 App/框架组件用的转发层，真正执行在 native `miuibooster` 一侧，详见上述报告第3节。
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
| 6 | `computility.cpulevel`/`gpulevel`（2.6节，确认非降频但可顺手优化） | **OWNER 2026-12-24 已拍板执行**：把 `product/etc/build.prop` 里 `persist.sys.computility.cpulevel`/`persist.sys.computility.gpulevel` 从 `1` 改成 `5`（HIGH 档）。非降频修复，纯粹顺手优化 | `product/etc/build.prop` 第185/186行文本编辑；**注意：这是本项目第一个"非APK系统文件"的改动，目前固件重打包层完全没搭建，这个改动暂时只能先记录，等重打包流程就位后一起落地**，不属于 `patch_apk.py`/`patch_apk_override.py` 能处理的范围 |
| 7 | `framepredict_dynconfig.xml`/`miuibooster` 原生二进制（2026-12-24 补充确认，详见 `analysis/reports/perf_cleanup/miuibooster_temp_state_findings.md` 第2节） | **确认方案3（`framepredict_dynconfig.xml` 的 `<trig>` big/pri 拉满）低风险可执行**：miuibooster 原生二进制已反编译确证只**读**`scaling_max_freq`（从不写），`<thermal>` 表只是"是否批准一次 perf-lock 升频请求"的门槛参考值，不是硬限频写入；清空/拉满这张表不会误触任何 cpufreq 硬写入路径，也不会影响 1-2节的硬件安全线（miuibooster 和 mi_thermald/kernel 是完全独立的两套机制）。但该表拉满后**解除不了**mi_thermald（2.1节）/PowerKeeper（2.2/2.3节）等其他机制设下的真实限频，不要指望它单独达成"不降频"效果，需配合方案1/2一起看 | 直接编辑 `/system_ext/etc/framepredict_dynconfig.xml`（与方案3相同，不涉及签名/APK） |

**追加说明（2026-12-24）**：第4节第2、4项的悬而未决的点，已通过 IDA 反编译原生二进制彻底解决（结论见上表第7行及 `analysis/reports/perf_cleanup/miuibooster_temp_state_findings.md`），表1号方案的"内核trip point真实数值"缺口也已在第7.A节解决；仍待 owner 决策的是第4节第2点提到的"SS-CPU0/SS-CPU6起点要不要也统一推迟"这一具体数值选择，和第4节第5点"刷新率降级算不算清理范围"。
| 7 | `framepredict_dynconfig.xml` 的 miuibooster 消费机制阻塞问题（2026-12-24 已用 IDA 解决，见 `analysis/reports/perf_cleanup/miuibooster_temp_state_findings.md` 第2节） | 第3项原方案的前置阻塞（"需要先确认 miuibooster 消费逻辑，避免清空后拒绝工作/回退更保守默认值"）已解除：确认 miuibooster 对 `big`/`pri` 只做只读比较（`BoostCenter::scalingMaxFreq` 内部 `open(path, O_RDONLY)`），用作"是否批准一次 frame rescue 升频请求"的门槛，全二进制未发现任何写 `scaling_max_freq` 或其他 cpufreq 节点的代码路径——miuibooster 本身不会因为这份 XML 被清空/改宽松而写坏任何频率文件或崩溃回退。第3项方案可直接按原计划执行，不需要额外真机验证这一步 | 不涉及文件改动，仅更新第3项方案的前置条件判断；执行方式仍沿用第3项（直接编辑 `/system_ext/etc/framepredict_dynconfig.xml`） |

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

### 6.3 充电功率/充电速度限制排查——结论：**已排查，未发现独立于温度安全线之外的限制证据（原7个盲区二进制已于2026-12-23补充排查，见第7.B节，结论有更新）**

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

**更新（2026-12-23，见第7.B节）**：上述7个盲区二进制已全部补充排查完毕。结论有实质性更新——`qti_battery_charger_main.ko`（内核充电驱动模块）**确认存在**按thermal分级的FCC快充电流限流表（`thermal_fcc_step`/`thermal_fcc_ua`）和58.0°C电池温度触发的"强制切换充电状态"逻辑，且`charge_control_limit`这个sysfs节点的真正写入方已确认就是这个模块（此前6.3.2节的遗留疑问已解决）。但仍未找到"电池健康80%上限"的具体数值字面量。其余6个文件（`micharge-service`疑似有转发接口但无具体数值、`health-service.qti`/`usb-service.qti`/`charger-ulog-glink.ko`/`charger_diag.cfg`确认没有、`usb.gadget-service.qti`命中的是标准PD协议限电非JEITA）结论不变。详见第7.B节逐项证据。

---

## 7. 内核trip point真实数值 + 充电HAL盲区补充调查（2026-12-23）

状态：**补充调查，仍是静态分析，未执行任何改动**。原始数据来自新鲜从固件抽取的 `trippoint_charginghal_out/`（dtbo.img + vendor_boot.img 的设备树已用 dtc 反编译为 15 个 .dts 文本；7 个此前从未提取过的充电相关二进制已做完整 strings 分析）。本节解决第1.1节"未读到具体数值"和第6.3节"已排查但未发现≠已证明不存在"这两个缺口，1-6节内容不改动。

### 7.A 内核 trip point 真实数值（解决第1.1/1.3/4.1/4.2节的缺口）

#### 7.A.1 数据来源与方法

- `dtbo.img` 拆出 4 个 overlay fragment（`dtbo.img.fdt0~3.dts`，对应不同 AP 分区变体但内容基本一致），`vendor_boot.img` 自带的 `vendor_boot_dtb` 拆出 11 个 board/SoC 变体（`vendor_boot_dtb.fdt0~10.dts`）。15 个 dts 文件逐一解析，提取每个 `thermal-zones` 节点下 `trips { tripN { temperature; type; hysteresis; } }` 的原始十六进制毫摄氏度值，换算为摄氏度（`value_mdeg / 1000`）。
- 共解析出 77 个不同名称的 thermal zone、570 次节点出现（跨15文件）、1365 条 trip 记录。11 个 vendor_boot 变体中，CPU/GPU/NPU/Modem 核心相关 zone 的 trip 数值**逐变体完全一致**（见下方表格，已核对全部11份），只是部分变体缺少 `cpu-0-4/5`、`cpu-1-4~7`、`nspss-*`、`gpuss-0/1`（拆分双 GPU 核）等次要/可选 zone（手机号/平台裁剪差异），数值本身不随变体漂移。

#### 7.A.2 CPU/GPU/SoC 核心硅片相关 zone（节点名含 cpu/gpu/cpuss/gpuss/mdmss/nspss/aoss/ddr 等）

| Zone（节点名） | 挂载的 thermal-sensors | trip 名 | 温度(°C) | type | 证据位置 |
|---|---|---|---|---|---|
| `cpu-0-0` / `cpu-1-0`（大核集群各自首个核心） | phandle `0x163/0x178 0x01` 等 | thermal-engine-config | 125 | passive | `vendor_boot_dtb.fdt0.dts:8708-8734`附近同构节点 |
| | | thermal-hal-config | 125 | passive | 同上 |
| | | reset-mon-cfg | **115** | **hot** | 同上 |
| `cpu-0-1~5` / `cpu-1-1~7`（大核集群其余核心） | 同上 | thermal-engine-config / thermal-hal-config | 125 / 125 | passive / passive | — |
| | | cpuN-emerg(0)-cfg | **110** | passive | — |
| | | reset-mon-cfg | **115** | **hot** | — |
| `cpuss-0` / `cpuss-1`（CPU cluster 聚合传感器） | phandle `0x163/0x16b 0x01~0x02` | thermal-engine-config | 125 | passive | — |
| | | reset-mon-cfg | **115** | **hot** | — |
| `gpuss` / `gpuss-0` / `gpuss-1`（GPU） | phandle `0x163/0x16b 0x0b~0x0d` | thermal-engine-config / thermal-hal-config | 125 / 125 | passive / passive | `vendor_boot_dtb.fdt0.dts:8708-8737` |
| | | **tj_cfg** | **95** | **passive** | `vendor_boot_dtb.fdt0.dts:8727-8732`（`temperature=<0x17318>`=95000m°C, `hysteresis=<0x1388>`=5°C） |
| | | reset-mon-cfg | **115** | **hot** | `vendor_boot_dtb.fdt0.dts:8734` |
| `nspss-0~2`（NPU/AI加速器） | phandle `0x178 0x05~0x07` | thermal-engine-config / thermal-hal-config | 125 / 125 | passive / passive | — |
| | | junction-config | **95** | passive | 与GPU的`tj_cfg`同温度、同语义（结温） |
| | | reset-mon-cfg | **115** | **hot** | — |
| `mdmss-0~3`（Modem子系统） | phandle `0x176/0x178 0x0a~0x0d` | thermal-engine-config | 125 | passive | — |
| | | reset-mon-cfg | **115** | **hot** | — |
| `ddr` | phandle `0x176/0x178 0x01/0x09` | thermal-engine-config | 125 | passive | — |
| | | ddr0-config | **90** | passive | — |
| | | reset-mon-cfg | **115** | **hot** | — |
| `aoss-0` / `aoss-1`（Always-On子系统） | phandle `0x163/0x176/0x178` | thermal-engine-config | 125 | passive | — |
| | | reset-mon-cfg | **115** | hot（部分变体此节点type写成passive，温度仍115，见`fdt5~9.dts`） | — |

**关键结论1：所有 CPU/GPU/NPU/Modem 核心 zone 都没有 `critical` trip**，这15个dts文件里出现 `critical` 类型的，只有 PMIC 温度区（7.A.3节）。换句话说，**内核层面对核心硅片的最高分级是 `hot`=115°C**（触发 cdev 降频/关核），再往上没有内核直接触发的"critical→强制关机"动作——这和1.1节原先猜测的"critical trip 直接关机"机制不完全吻合，需要owner知悉这个更正。

**关键结论2：GPU（`gpuss`系列）和 NPU（`nspss`系列）各有一条命名为 `tj_cfg`/`junction-config` 的 trip，数值精确为 95°C passive**，与软件侧 mi_thermald 的 TTJ=95°C 软限**数值完全相同**。这不是巧合——`tj_cfg`（tj = thermal junction，结温）这个命名本身就在呼应 TTJ 的定义。可以认为：**95°C 这个数字在内核 DTS 里确实有一条硬件侧 trip 与之对应（GPU/NPU 的 tj_cfg/junction-config），但 CPU（`cpu-*`/`cpuss-*`）系列没有 95°C 这一级**，CPU 这边比 95°C 更早触发的是 110°C 的 `cpuN-emerg-cfg`（仅次要核心有）和 115°C 的 `reset-mon-cfg`（hot，全部核心都有）。

**关键结论3：触发顺序对比（以GPU为例）**：35-53°C（mi_thermald软件调度，2.1/1.2节）→ **95°C（DTS硬件 tj_cfg，本次新确认）与TTJ软限同时到达，两者几乎是同一道线**→ 115°C（DTS硬件 hot/reset-mon-cfg，比95°C晚20°C触发）→ 125°C（DTS硬件 passive，thermal-engine-config/thermal-hal-config，理论上比hot还高，命名虽是passive但数值更高，需留意这是"工程/HAL侧的另一级配置"而非线性递增的用户可见序列）。CPU核心没有95°C这一级，其"早于115°C hot"的下一级是110°C的emerg-cfg（仅部分核心）。**95°C软限对GPU/NPU而言不早不晚、基本贴着硬件tj_cfg走；对CPU而言95°C软限比最近的硬件档位（110°C emerg-cfg）更保守、提前15°C就收紧了**。

#### 7.A.3 外围/电池/充电口/PMIC其他rail相关 zone（节点名含 battery/chg/pm6450_tz 等）

| Zone | thermal-sensors | trip | 温度(°C) | type | 证据位置 |
|---|---|---|---|---|---|
| `pm6450_tz`（PMIC温度，供CPU0-3 cooling-map用） | phandle `0x08` | trip0 | 95 | passive | `dtbo.img.fdt0.dts:467-472` |
| | | trip1 | 115 | hot | `dtbo.img.fdt0.dts:474-478` |
| | | **trip2** | **145** | **critical** | `dtbo.img.fdt0.dts:480-484`（`temperature=<0x23668>`=145000m°C） |
| `pm7250b_tz`（PMIC温度，供modem/CPU4-5 cooling-map用） | phandle `0x13` | trip0 | 90 | passive | `dtbo.img.fdt0.dts:1278`附近 |
| | | trip1 | 115 | hot | 同上 |
| | | **trip2** | **145** | **critical** | 同上 |
| `pm8010e_tz`（PMIC温度） | phandle `0x0b` | trip0 | 95 | passive | `dtbo.img.fdt0.dts:541`附近 |
| | | trip1 | 115 | hot | 同上 |
| | | **trip2** | **145** | **critical** | 同上 |
| `charger-therm`/`cpu_therm`/`quiet_therm`/`pa_therm1`/`pa_therm2`/`sys-therm-3/4/6/9` 等外设温度点 | 各自phandle | 仅1-2个 passive trip | 125（个别115/125混合，无一低于95） | passive | `dtbo.img.fdt0.dts` 对应节点 |
| `pm7250b-bcl-lvl0~2`（电池电流限制告警） | phandle `0x14 0x05~07` | 3个trip | ≈0.0001/0.1/0.1（原始值极小，单位可能非标准毫摄氏度，疑为BCL电流/电压告警而非温度，需后续专项核实但不影响本节CPU/GPU结论） | passive | — |

**关键结论4（owner最关心的问题的答案）**：真正拥有"critical"级别（145°C）、会被内核认定为硬件安全终点的，是三个 **PMIC 温度区**（`pm6450_tz`/`pm7250b_tz`/`pm8010e_tz`），不是 CPU/GPU 自身的 thermal zone。CPU/GPU/NPU 自己的 zone 最高只到 `hot`=115°C（无critical）。但 `pm6450_tz` 通过 cooling-map 直接控制 `cpu0_pause`~`cpu3_pause`（`dtbo.img.fdt0.dts:2656-2659`），`pm7250b_tz`/`pm7250b-bcl-lvl*` 控制 `cpu4_pause`/`cpu5_pause`/`modem_lte_dsc`等（`dtbo.img.fdt0.dts:2647-2653`），GPU 则被 `socd`节点下的`msm_gpu` cooling-map（`dtbo.img.fdt0.dts:2648`）控制——即 **CPU/GPU 的物理降频/关核动作，最终是被 PMIC 温度区的 trip（95/115/145°C）和 CPU/GPU 自身 zone 的 trip（95 tj_cfg GPU专属/110 emerg CPU专属/115 hot 全部）共同触发的，两条链路并行，145°C critical 是目前能读到的最高一级硬件判据**。

综上，第1.1节"未读到具体数值"的缺口已解决：**内核trip point的真实物理安全线是 95°C（GPU/NPU的tj_cfg/junction-config passive，与TTJ软限数值重合）→ 110°C（CPU次要核心的emerg-cfg passive）→ 115°C（所有CPU/GPU/NPU/Modem/DDR/AOSS zone共有的hot）→ 145°C（PMIC pm6450_tz/pm7250b_tz/pm8010e_tz的critical，是目前读到的最高硬件判据）**。95°C TTJ软限相对GPU/NPU硬件trip几乎同步触发，相对CPU硬件trip（110/115°C）则提前15-20°C收紧，是比硬件更保守的软件层。

#### 7.A.4 删除 `MONITOR-BCL` 之后，是否还有独立于 mi_thermald 之外的硬件保护？（2026-12-24 追加，详见 `analysis/reports/perf_cleanup/miuibooster_temp_state_findings.md` 第6节）

对应 owner 待决策事项：`MONITOR-BCL`（`sensor BAT_SOC`，`device hotplug_cpu2+hotplug_cpu3+hotplug_cpu6`，17份场景数值相同）是防止电池老化内阻升高、大电流下电压跌落到烧坏SoC供电轨的软件兜底，删除前需要知道有没有独立的硬件兜底。

- **已确认（DT证据）**：本表里 `pm7250b-bcl-lvl0~2` 这3个"伪trip"（温度字段异常小，此前标注疑为非温度量）现已确认是 PMIC 内硬件电流/电压比较器 **`bcl@1d00`（`compatible = "qcom,bcl-v5"`）**的3级中断（`interrupt-names = "bcl-lvl0/1/2"`）在内核 thermal 框架里的封装。`dtbo.img.fdt0.dts:2648-2659` 显示这3级中断各自通过**内核** cooling-map 直接挂到 `msm_gpu`（GPU降速）、`modem_lte_dsc`/`modem_nr_dsc`（基带降速）、`cpu4_pause`~`cpu7_pause`（CPU核心pause）——**这条链路由内核 thermal framework 自己驱动，和 `mi_thermald` 进程、`thermal-*.conf` 里的 `MONITOR-BCL` 段（走 `BAT_SOC` 指标）是两条独立信号源**。结论：**删除 conf 里的 `MONITOR-BCL` 段，不会移除这条内核级 BCL 硬件中断响应链路**，它依然会在PMIC检测到电压跌落时独立生效（降GPU/基带/CPU4-7，不含CPU2/3/6——这是和conf软件段`hotplug_cpu2+cpu3+cpu6`覆盖范围不同的另一组核心）。
- **未确认/inconclusive（真正意义的 UVLO/OCP 自主断电电路）**：全仓库（含本节`dtb/`全部15个文件、`bundle/tree/`、`qti_battery_charger_main.ko`的strings、`charginghal/`全部文件）搜索 `UVLO`/`OCP`/`under-voltage`/`over-current`/`brownout` 等关键词**零命中**。这既不能证实也不能证伪——PMIC的UVLO/OCP按惯例是芯片流片写死或OTP配置的模拟电路参数，**本来就不会出现在Linux device tree的文本属性里**（DT里能看到的都是需要通知AP/带中断的子系统，如这里的`qcom,bcl-v5`）。**一般工程常识评估（非固件证据，仅供参考）**：PM6450/PM7250B/PM8010这类面向移动SoC的多路开关电源PMIC，按行业惯例每路buck/boost基本都会有独立于处理器软件的UVLO/OCP模拟保护（AP未启动/已crash时PMIC也要能自保），触发表现通常是**立即断电（硬关机）**而非BCL式的渐进软件降速。若此常识成立，删除`MONITOR-BCL`后最坏情况应是：先触发上面已确认的硬件BCL中断→内核降速，若电压跌得更快更低，PMIC的UVLO/OCP（若存在）会在更底层自主断电（表现为突然关机），不会导致电气损伤；但**没有该PMIC具体型号datasheet或真机验证，这一条不能和本节其他二进制级证据同等confidence对待**。

#### 7.A.5 `bin_mi_thermald` 完整函数功能普查（2026-12-24 追加，详见 `analysis/reports/perf_cleanup/mi_thermald_full_function_inventory.md`）

对应 owner 诉求：在考虑更激进地放宽/重写 mi_thermald 的 thermal mitigation 配置之前，先排除"有没有尚未调查到的函数涉及SAR/RF暴露或充电安全互锁"。方法：IDA Hex-Rays 对该91KB ELF做**全量**反编译（103个有实现体的函数，另154个为libc PLT桩），逐一归类。

- **分类统计**：(a)核心引擎78个、(b)CPU/GPU热缓解8个、(c)电池/充电相关监控4个、(d)网络/基带限速0个专属函数、(e)SAR/RF/合规0个、(f)日志/诊断/编译器样板13个。
- **SAR/RF暴露/合规：明确核实为无**（非"没搜到"）——固件里有一张认识 `pa_2gtherm`/`pa_4gtherm`/`modem_therm`/`modem1_pa0-1` 等PA/基带传感器名字的识别表，但只被 `get_key_tz_msg_index` 用于日志/编号识别，不参与任何权重计算或限速判断；17份conf里没有一个zone的`sensor`字段用到这些名字；全二进制没有proximity/光感相关代码路径。
- **新发现**：`MONITOR-WIFI-LIMIT`/`MONITOR-MODEM-5GTO4G`（WiFi限速、5G→4G切换）与 `TEMP_STATE` 是**同一套机制**——都经 `generic_devices_init`→`generic_set_level` 写入纯状态sysfs节点（`wifi_limit`/`modem_limit`/`poor_modem_limit`，`thermald-devices.conf`里同样只有`path`无`cooling_name`），都读同一个VIRTUAL-SENSOR合成温度。即 mi_thermald 自己从不直接调低WiFi/基带发射功率，只是写一个分类数值，真正响应动作在本二进制之外（未审查）。若后续清理"省电/体验类"降频，这组zone与TEMP_STATE同属可清理类别，处置边界也相同。
- 未发现充电安全互锁相关新代码路径（充电决策逻辑仍在内核 `qti_battery_charger_main.ko`，不在本二进制）。

#### 7.A.6 Dummy-stub/彻底删除 mi_thermald 的影响评估 + VIRTUAL-SENSOR 改接真实TTJ硬件zone的可行性（2026-12-25 追加，IDA Hex-Rays 对 `bin_mi_thermald` 新增函数级反编译，未执行任何改动）

对应 owner 待决策事项：mi_thermald 软件侧温度节流过于保守，owner 在"整体 dummy-stub/删除该守护进程"与"把 VIRTUAL-SENSOR 改接到真实TTJ硬件zone"两条路线之间二选一，需要并行调查两条路线各自的影响/可行性，决策依据参见下方两部分。方法：IDA headless idalib 反编译 `devices_init`(0xc7e4)、`boost_init`(0x1152c)、`boost_monitor`(0x118b8)、`cpu_atc_enable_thread`(0x6bb0)、`virtual_read_temp`(0xadb8)、`simulated_sensor_init`(0x11db8) 全部函数体；交叉核对 `trippoint_charginghal_out/dtb/` 全部15个dts文件里 `qcom,tzone-names`/`*_tj_cfg =`/`*_config =` 属性。

##### Part A：dummy-stub / 彻底删除 mi_thermald 的影响

**1. init.rc 启动方式 —— 不会导致系统级重启循环或 init panic**

`bundle/tree/vendor/etc/init/init.mi_thermald.rc`：
```
service mi_thermald /system/vendor/bin/mi_thermald
    class main
    user root
    group system
    seclabel u:r:mi_thermald:s0
```
`class main`，**没有 `critical` 标志，也不是 `class core`**。Android init 的"4分钟内崩溃4次→重启进入recovery"升级机制只对标了 `critical` 选项的服务生效，这里没有。二进制缺失时 `start mi_thermald` 只是 exec 失败、写一行 init 日志，不会 panic；若用 dummy-stub（进程存在但函数体全部 no-op），进程正常 fork/exec 成功，更不会触发任何崩溃重试逻辑。**结论：无论删除整个服务条目还是 dummy-stub 二进制本身，都不会触发系统级重启循环或 init panic**。

**2. 下游读取方 —— 都是单向只读消费者，mi_thermald 消失后节点"冻结"或退回内核默认值，不会挂起/误判**

- `temp_state`：`thermald-devices.conf`（`thermal_out/conf/thermald-devices.conf:20-26`）显示该节点 `path:/sys/class/thermal/thermal_message/temp_state`，mi_thermald 只是 `__open_2(path, O_RDWR)` 打开**已存在**的节点（厂商 `thermal_message` 驱动类的产物，不是 mi_thermald 自己创建的 sysfs 文件）。下游唯一确认的读取方 `ThermalManager.java`（6.2.2/6.2.3节已记录）用的是普通 `FileInputStream` 一次性读取+`FileObserver`监听写入事件，**没有任何"等待写入方存活"的阻塞逻辑**。mi_thermald 消失后该节点不会消失，只会停在最后一次写入的值（若进程运行中被杀）或内核驱动自身的上电默认值（若从未写入过，一般工程惯例是0=无异常，重启后即长期稳定为此值）。最坏情况是 PowerKeeper 的60Hz锁刷新率停在某个旧状态不再解锁（UX小问题），不是安全问题；多数情况下（尤其是重新刷机后全新开机）该节点会稳定读到"无异常"，反而更贴近 owner "不要有非硬件降频"的目标。`wifi_limit`/`modem_limit`/`poor_modem_limit` 结构完全相同（7.A.5节已确认是同一套 `generic_devices_init`/`generic_set_level` 机制），下游消费者未定位但同理：单向只读、无写入方不会挂起。
- **结论：没有发现任何下游组件因为"写入方消失"而挂起或崩溃的代码路径**，全部是"停在某个值不再变化"的静态语义，不是"等待更新"的阻塞语义。

**3. miuibooster/mcd 对 mi_thermald 存活的真实依赖 —— 比"BOOST_LIMIT 只读闸门"更深一层：mi_thermald 本身就是 boost 请求的执行者**

Hex-Rays 反编译 `boost_init`(0x1152c)+`boost_monitor`(0x118b8) 发现：`/sys/class/thermal/thermal_message/boost` 这个节点的写入方是**另一个独立二进制 `/system_ext/bin/mcd`**（该二进制strings命中同一路径，见`binstr_out/s/system_ext_bin_mcd.strings.txt:280`及多份jadx `mcd.analysis.txt:413`），**真正消费/执行这个boost请求的是 mi_thermald 自己**——`boost_monitor` inotify监听该节点，解析出`cpuN:freq`/`cpumask:mask`格式的boost请求后，直接调用per-CPU/per-hotplug设备的`+72`处 set_level回调（即`thermal_cpu_set_level`/`std_cpu_set_level`/`hotplug_set_level`，和降频共用同一套设备结构体）把CPU频率临时顶高。**"BOOST_LIMIT" 本身甚至不是一个真实sysfs路径**：`devices_init`(0xc7e4)尾部硬编码创建了一个名为`"boost_limit"`的伪设备，`fd`字段被直接写死为`-1`（从未`__open_2`打开过任何文件），`generic_set_level`对它的写入调用因此必然静默失败——但`select_device_target`在调用这个空写之前仍会把算出来的target值写进设备结构体`+84`偏移；`boost_init`里`qword_17B98 = get_tdi_info("boost_limit")+84`直接拿到这个纯内存字段的指针，`boost_monitor`判断`*(int*)qword_17B98<=0`（即VIRTUAL-SENSOR算出的温度未超48°C/`MONITOR-BOOST_LIMIT`的trig阈值）才放行boost。**这整条链路（gate判断+boost执行）完全在mi_thermald进程内部闭环，没有任何外部组件读写过一个叫"boost_limit"的sysfs文件**。
- **影响**：mi_thermald 被删除/dummy-stub后，`mcd`继续往`/thermal_message/boost`写入请求字符串会成功（节点由内核/厂商驱动承载，不依赖mi_thermald存在），**但不再有任何进程消费它**——`FrameRescueCenter`/`mcd`发起的临时CPU升频请求（"frame rescue"）全部变成静默空操作。这是一个**功能性退化**（游戏/重载场景下失去临时boost能力），**不是安全问题**，也不会导致`mcd`/miuibooster自身崩溃或挂起（fire-and-forget写入）。

**4. TTJ 写入是纯反应式的，从不写入"更不安全"的值；删除后的残留风险有明确上界**

`cpu_atc_enable_thread`(0x6bb0)完整反编译确认：该线程**只在收到`/sys/class/thermal/thermal_message/atc_enable`节点的写入事件（inotify）后才会写`/sys/kernel/thermal/ttj`**，函数体内**不存在任何无条件/启动时的初始写入**。且无论ATC是否启用，写入的始终是同一个95000基准值（"TTJ 95000 95000 95000"，或ATC启用时"TTJ %s 95000 95000"，`%s`来自另一个独立节点`/sys/kernel/thermal/atc`的校正量）——**没有任何代码路径会写出比95000更宽松的TTJ值**。
- 删除/dummy-stub mi_thermald 后，这条用户态TTJ写入永久不再发生。`/sys/kernel/thermal/ttj`这个节点本身在从未被写入时的内核侧编译默认值是多少，**本仓库没有该驱动的内核源码，无法证实**（与7.A.4节PMIC UVLO/OCP"查不到≠不存在"同一类不确定性，用同样的 epistemic 标准对待，不升级为确定结论）。
- 但这个不确定性**有明确上界**：7.A.2/7.A.3节已独立确认（DT级证据，内核启动时直接从设备树加载，完全不依赖任何用户态进程存活）——GPU/NPU 各自有一条`tj_cfg`/`junction-config`=95°C passive trip；CPU/GPU/NPU/Modem/DDR/AOSS**全部**zone共有`hot`=115°C trip；三个PMIC温度区有`critical`=145°C trip 并通过cooling-map直接控制CPU0-7/modem/GPU的pause/降速。这几层**不经过mi_thermald，也不经过`/sys/kernel/thermal/ttj`这个节点**。即使最坏情况下`ttj`节点的内核编译默认值比95°C更宽松，上面这几层DT硬件trip依然会在115°C（hot）、145°C（PMIC critical）止损，不存在"完全不设防、一路烧到物理损坏"的情形。

**Part A 结论（安全性判定）**：**dummy-stub 或彻底删除 mi_thermald 整个进程是安全的**，给定本项目已独立确认的内核 DT trip point（95/110/115°C，7.A.2）、PMIC critical=145°C（7.A.3）、BCL硬件中断链路（7.A.4）均不依赖 mi_thermald 存活。精确的残留风险只有两项，均非安全问题：
  - (a) **功能性退化（确定会发生）**：`mcd`/FrameRescue 发起的临时CPU升频（boost）请求会变成静默空操作，因为 mi_thermald 本身（不只是"BOOST_LIMIT闸门"）是这条链路唯一的执行者。
  - (b) **有上界的未确认项（不构成实质风险）**：`/sys/kernel/thermal/ttj`节点在从未被用户态写入时的内核编译默认值未经本仓库证据证实，但即使它比95°C宽松，也会被独立存在的115°C硬件hot trip和145°C PMIC critical trip兜底，不存在无保护的结温失控路径。

---

##### Part B：VIRTUAL-SENSOR 改接真实TTJ硬件zone的可行性

**1. 哪个真实内核thermal zone对应TTJ=95°C结温保护**

交叉核对本次15个dts文件的`qcom,tzone-names`/`gpu0_tj_cfg =`/`gpu1_tj_cfg =`/`nspss_N_config =`字符串属性（`trippoint_charginghal_out/dtb/vendor_boot_dtb.fdt0~10.dts`及`dtbo.img.fdt0~3.dts`），确认：
- GPU：单GPU核心变体注册为 `gpuss`（`qcom,tzone-names = "gpuss"`，`gpu_tj_cfg = "/soc/thermal-zones/gpuss/trips/tj_cfg"`，出现在fdt5~10共6个变体），双GPU核心变体注册为 `gpuss-0`/`gpuss-1`（`qcom,tzone-names = "gpuss-0", "gpuss-1"`，fdt0~4共5个变体），均带名为`tj_cfg`的trip=95°C passive（7.A.2节原始数值）。
- NPU：`nspss-0`/`nspss-1`/`nspss-2`三个zone，各带名为`junction-config`的trip=95°C passive（与GPU数值相同，语义同为结温）。
- **CPU没有对应档位**：`cpu-0-*`/`cpu-1-*`/`cpuss-0`/`cpuss-1`系列zone最早的trip是110°C（`cpuN-emerg-cfg`，仅次要核心）然后115°C（`hot`，全部核心），**不存在CPU自己的95°C硬件trip**（7.A.2关键结论2已记录）。
- `qcom,tzone-names`这个DT属性值即为内核注册后 `/sys/class/thermal/thermal_zoneN/type` 实际读到的字符串（Qualcomm平台标准命名约定），具体本机是`gpuss`单档还是`gpuss-0`/`gpuss-1`双档取决于芯片变体，**改动前需要真机 `cat /sys/class/thermal/thermal_zone*/type` 核对**，本次仅静态dts证据不足以唯一确定。

**2. `cpu_therm` 是否就是那个真实zone —— 不是，是另一个不代表硅片结温的板级/体感传感器**

7.A.3节已把 `cpu_therm`/`quiet_therm`/`charger-therm`/`pa_therm1`/`pa_therm2`/`sys-therm-3/4/6/9` 归为"外围/电池/充电口/PMIC其他rail相关 zone"一类，这些zone各自只有1-2个trip，数值是**125°C passive**（个别混115/125），和GPU/NPU的`tj_cfg`/`junction-config`=95°C、CPU的`cpuN-emerg-cfg`=110°C/`hot`=115°C在**节点名、phandle、数值**三方面都对不上。`cpu_therm`大概率是贴近CPU封装外侧或主板上的NTC热敏电阻（板级/体感温度），不是芯片内部的结温传感器。**`quiet_therm`更不是**——它是VIRTUAL-SENSOR四路里权重23.6%的那个分量，命名和7.A.3节的"外围温度点"分类一致，语义上接近机身某处的"安静区"环境采样点。**结论：`cpu_therm`/`quiet_therm` 都不代表真实硅片结温，和owner假设(b)一致**。

**3. 单传感器直通的conf语法/算法可行性 —— 机制上支持，但不建议整体替换共享的 `[VIRTUAL-SENSOR]` 定义**

Hex-Rays反编译`virtual_read_temp`(0xadb8，`virtual_read_temp_0`@0xba60同构)确认算法是通用循环：按`sensors`数组个数（结构体`+96`）逐个累加`temp*weight`，循环结束后**只除一次**`weight_sum`（`+88`），再加一次该VIRTUAL-SENSOR自己的`compensation`（`+92`）和**一个全局的、与具体某个VIRTUAL-SENSOR无关的加性修正值**`dword_169AC`（由`board_sensor_temp_comp_thread`@0x6a80监听`board_sensor_temp_comp`节点写入，7.A.5节未提及的细节，这次新确认）。该循环对sensor个数**没有任何特判**——`sensors=1`时循环只跑一次，`weight=1000`/`weight_sum=1000`时等价于`raw_temp*1000/1000=raw_temp`，不存在除零或越界问题（只要`weight_sum≠0`，本提案里是1000）。**唯一需要owner知悉的细节**：即使把该VIRTUAL-SENSOR自己的`compensation`设成0，结果仍会被全局`dword_169AC`加成，不是绝对意义的"裸透传"——不过这个全局修正当前也在影响现有的4路混合值，不是本次改动引入的新偏差。

**但有一个更根本的问题**：`VIRTUAL-SENSOR`这个名字在同一份conf文件里被8个不同领域的zone共享（`thermal-normal.conf`：`MONITOR-TEMP_STATE`刷新率锁、`SS-CPU0`/`SS-CPU6`CPU降频曲线、`MONITOR-GPU`、`MONITOR-BACKLIGHT`、`MONITOR-CCC`热插拔、`MONITOR-BOOST_LIMIT`、`MONITOR-WIFI-LIMIT`、`MONITOR-MODEM-5GTO4G`，均`sensor VIRTUAL-SENSOR`字段精确匹配同一个合成传感器实例）。如果直接把`[VIRTUAL-SENSOR]`这个共享定义本身改成"只读gpuss，weight 1000/1000/compensation 0"，**CPU降频曲线、WiFi/基带限速、刷新率锁会全部跟着GPU的结温走**——这是把一个不相关硅片（GPU）的温度错误接到CPU/WiFi/基带的降频判据上，对除`MONITOR-GPU`外的全部7个zone都是**正确性倒退**，不是"改接到更真实的硬件保护"。

**结论：技术上单传感器直通没有语法/算法层面的硬伤，但不应该整体替换共享的`[VIRTUAL-SENSOR]`定义**。真正和"TTJ=95°C结温保护"语义对得上的只有GPU（`gpuss`/`tj_cfg`）和NPU（`nspss`/`junction-config`）两个域；CPU没有对应的95°C真实档位（最近的是110/115°C），WiFi/基带/刷新率/亮度这几个zone本来就和"结温"无关（它们现在用的是"体感舒适度"混合值，参见0.1节复核结论），谈不上"改接到真实TTJ zone"。而且即便只对`MONITOR-GPU`做这个改动，7.A.2节已确认内核自己的`gpuss`/`tj_cfg`=95°C trip**不依赖mi_thermald的conf就会独立生效**——这个改动不会新增保护，只是让mi_thermald软件侧的GPU冷却曲线触发点和硬件实际trip对齐（放宽保守裕度），效果类似"把SS-CPU0/SS-CPU6起始温度推迟"这类已在2.1/1.3节讨论过的体验调校，而不是修补安全缺口。

**4. 若 owner 仍要推进，建议的具体改动（仅供审阅，未执行、未改任何文件）**

不要直接改写共享的`[VIRTUAL-SENSOR]`段（会连带错改CPU/WiFi/基带/刷新率），改为**新增一个独立单传感器段**，只让`MONITOR-GPU`的`sensor`字段指向它，其余7个zone的`sensor VIRTUAL-SENSOR`保持不变：

```diff
 [VIRTUAL-SENSOR]
 algo_type	virtual
 sensors	cpu_therm	quiet_therm	charger-therm	battery
 weight	333	236	-151	333
 polling	2000
 weight_sum	1000
 compensation	7884
 
+[GPU-REAL-ZONE]
+algo_type	virtual
+sensors	gpuss
+weight	1000
+polling	2000
+weight_sum	1000
+compensation	0
+
 [MONITOR-GPU]
 algo_type	monitor
-sensor	VIRTUAL-SENSOR
+sensor	GPU-REAL-ZONE
 device	gpu
 polling	2000
 trig	45000	47000
 clr	43000	45000
 target	1	4
```
（即：新增`[GPU-REAL-ZONE]`段，`sensors`字段写`gpuss`——若真机核对后发现本机是双GPU核变体，应改写`gpuss-0`+`gpuss-1`两路、`weight 500 500`、`weight_sum 1000`，保持等权平均；再把`[MONITOR-GPU]`的`sensor VIRTUAL-SENSOR`一行改成`sensor GPU-REAL-ZONE`，`trig`/`clr`/`target`数值是否也要重新设定为更贴近95°C的档位由owner决定）。需要在`thermal-normal.conf`及其余16份场景conf里凡是出现`[*MONITOR-GPU]`/`[MONITOR-GPU]`段的地方都同步加这段改动。**本次未对任何`thermal-*.conf`做实际编辑/重新加密写回，也未碰`keys/`目录**。

---

#### 7.A.7 快充专项复查：删除 mi_thermald 是否会导致快充速度被动回落（2026-12-25 追加，社区反馈触发的复核，IDA Hex-Rays 对 `bin_mi_thermald` 的 `screen_monitor`/`screen_monitor_0`/`usb_monitor`/`charger_temp_thread` 全文反编译 + `qti_battery_charger_main.ko` 新增函数级反编译，未执行任何改动）

**触发原因**：owner 看到其他小米/MIUI机型的社区反馈，提到删除/禁用 `mi_thermald` 后快充变慢。7.A.6节的"安全可删除"结论**没有专门检查过快充**，本节专门补这个缺口，结论是否定还是肯定不能靠7.A.6的结论自动套用，必须单独过一遍证据链。

**方法**：先把7.A.6节未展开反编译的4个"电池/充电相关监控"函数（`screen_monitor`/`screen_monitor_0`/`usb_monitor`/`charger_temp_thread`，此前只有一句话总结）逐个全文反编译，确认各自实际写入的sysfs路径和取值含义；再用这几个函数实际写入的设备名/路径，去 `qti_battery_charger_main.ko`（`dl/trippoint_art3/trippoint_charginghal_out/charginghal/qti_battery_charger_main.ko`，这次是完整文件，不是7.B.5当时`.MISSING.txt`占位）里反向核对是否有对应的读取/依赖逻辑；同时核对 `vendor.xiaomi.hardware.micharge-service`（小米快充协议/PD/QC握手HAL）的全部sysfs路径字符串有无交集。

**1. 四个函数的完整反编译结果（此前只有一句话总结，现在是全函数体级别的结论）**

- `charger_temp_thread`(0x6934)：**只读，不写**。inotify监听`/sys/class/thermal/thermal_message/charger_temp`的写入事件，触发后`normal_read()`读回该节点的值（0-8的小整数），乘1000后存入`dword_169A4`/`dword_169A8`（VIRTUAL-SENSOR合成算法的一路原始输入，7.A.6/6.2节已确认VIRTUAL-SENSOR是"舒适度"合成温度，不是任何PA/RF/充电专属传感器），变化时调用`update_sic_algo_info()`刷新"sic"算法状态。**这个函数本身对任何sysfs节点都没有写入动作**，是VIRTUAL-SENSOR的输入消费者，不是充电侧的输出产生者。
- `usb_monitor`(0xd890)：**只读，不写**。inotify监听`/sys/class/thermal/thermal_message/usb_online`，读回0/1存入全局变量`dword_17AA0`（"usb是否插入"状态标志，供其他zone判断上下文用）。**函数体内没有任何`write()`/`open(..., O_RDWR)`调用**，纯状态缓存。
- `screen_monitor`(0xd610) / `screen_monitor_0`(0x132c8)：都监听`/sys/class/thermal/thermal_message/screen_state`。`screen_monitor_0`只更新一个全局变量`qword_17BB8`（180秒轮询，纯缓存，无写入）。`screen_monitor`则在每次screen_state变化时额外调用一次`tdi_head`链表里名字匹配参数（传入字符串）的设备的`+9`偏移回调——这正是`generic_set_level`，设备名是`"battery"`（`devices_init`里`cooling_name:battery`的那个设备实例）。`generic_set_level`对`"battery"`/`"wireless_charge"`这两个设备名有特判：若待写值≥100，**按`screen_state`做`/100`或`%100`的进制切分**（亮屏取十位、灭屏取个位，本质是用同一个两位数字段同时编码"亮屏档"和"灭屏档"两个值），再把结果`snprintf`成ASCII字符串写入该设备已打开的`fd`。
- 这个`"battery"`设备的`fd`从何而来：`scan_cooling_device`(0xdb34，本次同样全文反编译复核)——遍历`/sys/class/thermal/cooling_device*/type`，`strcmp`精确匹配字符串`"battery"`（不是前缀/子串匹配），匹配上的那个`cooling_deviceN`的`cur_state`路径就是`generic_set_level`实际`write()`的目标。**结论：`screen_monitor`在屏幕亮灭切换时，会把`[MONITOR-BAT]`zone（`thermal-normal.conf`等17份conf里`device battery`段，`sensor VIRTUAL-SENSOR`，`trig 33000~45000`，`target 402~1515`）算出的目标值，连同亮灭屏分档，写进一个名为`"battery"`的内核thermal cooling device的`cur_state`节点。**

**2. 反向核对 `qti_battery_charger_main.ko`：这个`"battery"` cooling device 正是7.B.5节当时没找到绑定方的那个FCC分级限流cooling device**

- `battery_chg_probe`函数内：`devm_thermal_of_cooling_device_register(dev, np, **(battery power_supply实例)->desc->name, bcdev, &battery_tcd_ops)`——注册名参数取自`batt_psy_desc`（标准Android电池`power_supply`描述符）的`name`字段，对应`/sys/class/power_supply/battery/`，即注册出来的cooling device的`type`就是字面量`"battery"`——**和`mi_thermald`的`scan_cooling_device("battery", ...)`精确匹配，是同一个节点，不是同名巧合**。
- `battery_tcd_ops`三个回调：`get_max_state`→读`+628`偏移（`num_thermal_levels`，由DT `qcom,thermal-mitigation`15档FCC表`devm_kmalloc`时填入，7.B.5节已确认的3400→385mA那张表）；`get_cur_state`→读`+624`偏移（`curr_thermal_level`）；`set_cur_state`→调用`battery_psy_set_charge_current`，**完整反编译后确认**：按请求的level取`thermal_fcc_ua[level]`（或`thermal_fcc_step`回退档），组装一条`battery_chg_write()` IPC消息（opcode`0x10000800A`，走`pmic_glink`发给ADSP侧的充电固件），把ADSP实际允许的快充电流上限设为该档位对应的mA值。**这正是7.B.5节记录的"15级的切换由某个thermal zone的cooling-map驱动，但当时dts素材里该overlay fragment的target未解析，未能定位具体是哪个zone"那句话里缺失的那一环——现在核实：它根本不是由内核thermal governor通过DT cooling-map自动驱动的，全仓库`dtbo.img.fdt0~3.dts`的`cooling-maps`段逐一核对（GPU/基带/CPU各核心的cooling-map均已在7.A.6/BCL章节列出），没有一条引用这个`"battery"` cooling device；它是一个"哑"cooling device，设计上就是等用户态写`cur_state`。而全仓库范围内（`mi_thermald`103个函数 + `micharge-service`全部字符串 + 其余charginghal二进制）唯一一处对它执行`write()`的代码路径，就是`mi_thermald`的`screen_monitor`+`[MONITOR-BAT]`zone这条链。**

**3. 关键的方向性结论：这确实是一条"mi_thermald → 快充电流上限"的真实生效链路，但删除mi_thermald后的净效应和社区反馈的方向相反**

- `battery_chg_probe`里给`bcdev`结构体分配内存用的GFP标志是`0xDC0`（=`GFP_KERNEL`(`0xCC0`) | `__GFP_ZERO`(`0x100`)，即`devm_kzalloc`语义，反编译显示为`devm_kmalloc`但标志位证实是**清零分配**），`+624`偏移的`curr_thermal_level`字段在probe阶段**没有被任何代码显式赋值**，维持清零后的初始值`0`。`qcom,thermal-mitigation`表经`battery_chg_parse_dt`的"必须严格递减"校验（7.B.5节已记录的"Thermal levels should be in descending order"），即数组第0项`thermal_fcc_ua[0]`=3400mA（**全表最高档，不是最低档**）。也就是说：`curr_thermal_level`的**上电默认值对应的是最高快充电流档位，不是保守档位**，且这个cooling device在内核态完全被动——**从来没有任何代码会在`mi_thermald`缺席时把它主动推到某个低档位**，全仓库范围内（含`.ko`本身、`micharge-service`、`android.hardware.health-service.qti`、usb/usb.gadget两个HAL）没有找到任何"心跳/看门狗/超时回退"字符串或逻辑（搜索`timeout`/`watchdog`/`stale`/`heartbeat`关键词，`.ko`里唯一命中的是"timed out sending message"这类**pmic_glink IPC往返超时**，和"用户态守护进程是否存活"无关，只在真正发起一次IPC调用后才可能触发，和这条FCC链路的触发条件无关）。
- **因此：删除`mi_thermald`后，这个`"battery"` cooling device 的`cur_state`永远停在上电清零后的默认值`0`，对应表里最高档3400mA——即这条链路带来的净效应是"再也不会因为VIRTUAL-SENSOR综合温度超过33~45°C触发降档请求"，而不是"退回某个慢速默认值"。这和社区反馈"删除mi_thermald后快充变慢"的现象方向相反。**
- 需要强调的边界：这只是**众多独立快充电流决定因素之一**，且是"仅在该阈值被触发时才会去调低"的温度保护型限流，不是"决定是否允许快充"的开关或协商闸门。真正决定"这次充电是否协商进入快充模式、协商到多大功率"的逻辑——Xiaomi私有快充握手（`quick_charge_type`/`pd_authentication`/`apdo_max`/`fastchg_mode`，命中于`vendor.xiaomi.hardware.micharge-service.strings.txt:142,189,206,230,181`）、58.0°C强制切换充电状态（7.B.5节已记录）、以及`charge_control_limit`/`wlscharge_control_limit`其余sysfs路径——**全部走的是`/sys/class/power_supply/*`和`/sys/class/qcom-battery/*`命名空间，和`mi_thermald`唯一接触的`/sys/class/thermal/thermal_message/*`+这一个`cooling_device`节点完全没有交集**，逐条核对`micharge-service`全部360行字符串，**零命中**`thermal_message`/`charger_temp`/`screen_state`/`usb_online`等`mi_thermald`写入或读取的任何路径名。

**4. 社区反馈的likely真实原因（仅为未经本仓库证据证实的推测，供owner参考，不作为结论的一部分）**：其他机型/MIUI版本如果（a）把这个`"battery"` cooling device也绑进了内核thermal zone的cooling-map（即该机型DT配置不同，governor会在"没人维护cur_state"时自己按最后已知trip状态处理，行为可能和本机不同）、或（b）其充电HAL/framework层（本仓库未识别到的组件）确实存在"检测到thermal daemon心跳消失→主动保守限流"的上层逻辑、或（c）本身就是另一条完全不同的充电链路（比如`PowerManagerService`/`BatteryService`框架层对thermal服务缺失的误判）——这些在本机固件的现有证据范围内均未找到对应代码，无法证实也无法证伪，仅标注为"已知的不同可能性"。

**结论（本节核心交付物）**：

**(a) CONFIRMED，存在具体的、可验证的快充限流链路**：`mi_thermald`的`screen_monitor`+`[MONITOR-BAT]`zone是本机固件里唯一往`qti_battery_charger_main.ko`注册的`"battery"` thermal cooling device的`cur_state`写入数据的代码路径，而该cooling device直接驱动ADSP侧的FCC（快充电流上限，15档3400→385mA）。这不是推测，是完整走通"写入函数反编译→匹配字符串精确核对→注册方反编译→set_cur_state回调反编译→IPC调用确认"全链路后的结论。

**但方向和社区反馈相反，净效应不是"变慢"而是"这一条温度保护性降档请求永久不再发生"**：由于(i)该cooling device未被任何DT cooling-map绑定、只能被用户态写入，(ii)其清零后的默认`cur_state=0`对应表内**最高**档而非最低档，(iii)全仓库未找到任何心跳/看门狗/超时回退到保守档位的机制，删除`mi_thermald`后的确定性结果是"这个特定FCC保护路径永久停在最高档不再降档"，而不是"充电回落到慢速/保守默认值"。换句话说，**owner看到的社区反馈（删除mi_thermald导致快充变慢）如果属实，大概率不是本机固件这条链路的问题**——真正的握手/协商逻辑（Xiaomi快充协议、PD/QC、58°C强制状态切换）全部独立于`mi_thermald`，sysfs路径零交集，本节未发现任何改变这条结论的证据。

**对删除计划的影响**：不改变7.A.6节"可以删除"的整体结论，但需要在删除计划文档里新增一条**已知的、方向明确的次要影响**：删除`mi_thermald`后会丢失"VIRTUAL-SENSOR综合温度超过33~45°C时主动调低快充电流上限"这一条温度保护（会永久停在最高档3400mA，而不是像`modem_limit`/`wifi_limit`那样"停在某个旧值"）。这是**真实的、此前完全没有被7.A.6节覆盖到的行为变化**，性质上属于"损失一层温度保护边际"而不是"性能/体验倒退"，是否需要在清理前额外处理（例如把这条zone的target固定写一次、或保留一个极简的"仅看护这一个cur_state"的最小替代脚本）需要owner决策，**本节不代为决策，仅交付证据链**。

---

### 7.B 充电HAL盲区补充调查（解决第6.3节"已排查但未发现≠已证明不存在"的缺口）

本次对第6.3.3节列为"未排查范围"的7个二进制/文件做了完整strings分析+关键词命中回查。逐个结论如下：

#### 7.B.1 `vendor.xiaomi.hardware.micharge-service`（小米专有充电HAL，IMiCharge接口，103256字节）

- 命中关键词：`current`（`current_now`）、`capacity`、`charge_control_limit`、`health`（仅作为HAL名字`android.hardware.health`出现）。
- 核实结果：命中的 `/sys/class/power_supply/battery/charge_control_limit`（`vendor.xiaomi.hardware.micharge-service.strings.txt:188`）、`/sys/class/qcom-battery/wlscharge_control_limit`（同文件:124,150,235）**都是只读/转发用的 sysfs 路径字符串**，这个ELF本身只实现 `getBatteryCommonInfo`/`setBatteryCommonInfo`/`getChargeCommonInfo`/`setChargeCommonInfo`/`getTypeCCommonInfo`/`setTypeCCommonInfo`（AIDL `IMiCharge` 接口方法名，`strings.txt:25,30,40,44,68`）几个读写透传方法，**没有看到任何方法体字符串、阈值常量或百分比字面量能证明它自己主动写入限充逻辑**——`charge_control_limit`/`wlscharge_control_limit` 这两个节点名更像是被这个服务转发读/写请求的"管道"，而不是它自己决策"充到80%就停"的地方。另见 `night_charging`（`:215,251`）、`quick_charge_type`（`:189,230,269`）、`smart_batt`（`:263,308`）这几个字段名，语义上像是"夜间充电/快充类型/智能电池健康"开关的转发，但同样只有路径名和方法名字符串，**没有具体数值（如80%、某mA/mV上限）**。
- 结论：**看了，这是本次任务里最接近"软性充电限制"语义的二进制，但strings层面只找到"转发接口和sysfs路径名"，没有找到它自己写死的具体限值数字**。不能排除限值是从上游（qti_battery_charger_main.ko或ADSP固件）下发、这个HAL只是透传，但也不能证明"确实有限制"——因为连一个阈值常量都没读到。

#### 7.B.2 `android.hardware.health-service.qti`（标准高通health HAL，237872字节）

- 命中关键词：`health`（大量，但几乎全部是 `IHealth`/`healthd`/`HealthLoop`/`battery_scale.png` 等**HAL/charger UI动画自身的类名和资源名**，不是"电池健康限充"语义）、`current_max`/`voltage_max`（`strings.txt:503,552`，是 sysfs 路径 `%s/%s/current_max`、`%s/%s/voltage_max` 的格式化字符串，用于**读取并上报**`maxChargingCurrentMicroamps`/`maxChargingVoltageMicrovolts`这两个`HealthInfo`字段给上层，`strings.txt:268,543`）、`chargingPolicy`（`:417,569,622`，只是`healthd: setChargingPolicy fail`/`chargingPolicyPath not found`等错误日志，没有策略内容本身）。
- 结论：**看了，"health"命中全部是误报**——这是AOSP标准 `IHealth` AIDL 实现 + `healthd_mode_charger`（断电开机充电动画），负责上报电池状态、画关机充电动画，**没有发现任何主动限充/降速逻辑**，`current_max`/`voltage_max` 是只读上报字段不是写入限制。

#### 7.B.3 `android.hardware.usb-service.qti`（标准高通USB HAL，169800字节）

- hits.txt 为空（`android.hardware.usb-service.qti.hits.txt` 无任何关键词命中）。
- 结论：**看了，没有**。strings.txt 里没有 limit/cap/jeita/fcc/cv_/thermal 等任何关键词命中，判断这个二进制主要是USB模式切换/PD协商逻辑，和充电功率限制无关联字符串证据。

#### 7.B.4 `android.hardware.usb.gadget-service.qti`（标准高通USB Gadget HAL，103424字节）

- 命中关键词：`limit`（`restrict_cur`/`restrict_chg`/`moisture_detection_status`，`strings.txt`全文仅8行）。
- 核实结果：`failed to de-limit USB charge current`/`limitPowerTransfer error`/`limitPowerTransfer in_limit: %d`/`failed to limit USB charge current`（完整命中见`android.hardware.usb.gadget-service.qti.hits.txt:1-7`）——**这是USB-C PD协议里"limitPowerTransfer"标准方法的实现日志**（Android `IUsbGadget`/`IUsb` AIDL接口定义的标准方法，用于协商可用充电功率上限，不是小米自定义的"电池健康/JEITA"限充），同时命中`/sys/class/qcom-battery/restrict_cur`、`/sys/class/qcom-battery/restrict_chg`——这两个节点名字面意义是"限制电流/限制充电"，但 strings 层面只看到错误日志（"failed to limit..."），没有看到具体数值常量。
- 结论：**看了，有"功率限制"相关的标准PD协议代码路径（limitPowerTransfer+restrict_cur/restrict_chg sysfs节点），但没有找到JEITA温度分区或电池健康80%上限的证据**，这是USB-C PD协商层面的"对端请求限电"响应逻辑，不是电池保护策略。

#### 7.B.5 `qti_battery_charger_main.ko`（内核充电驱动模块，刚从vendor_dlkm拉出，121816字节，未strip）

- 命中关键词全部有意义，这是本次调查**唯一明确证实存在"软性充电功率限制机制"的二进制**：
  - `thermal_fcc_ua`、`thermal_fcc_step`、`num_thermal_levels`、`curr_thermal_level`、`thermal_levels`（`strings.txt:1108-1132`）——FCC= Fast Charge Current，这是一套完整的"按thermal_level分级限制快充电流"的数据结构字段名。
  - `qcom,thermal-mitigation`、`qcom,thermal-mitigation-step`（`:139,50`）——这是设备树里会配置的thermal mitigation电流表（DT属性名，本次dtb提取未在thermal-zones之外额外搜索这个属性值，具体每级多少mA未读到，只确认了"这个机制存在于驱动代码里"）。
  - `3BATTERY_CHG: %s: Thermal levels should be in descending order`（`:88`）、`3BATTERY_CHG: %s: Incorrect num_thermal_levels`（`:29`）、`3BATTERY_CHG: %s: thermal_fcc_step %d is invalid`（`:112`）——驱动在初始化时校验"thermal分级表必须递减"，证明这是一个真实生效的多级限流表，不是摆设字符串。
  - `3BATTERY_CHG: %s: POWER_SUPPLY_PROP_TEMP is %d, over 580`（`:218`）+ 紧接着 `6BATTERY_CHG: %s: battery force charging state during high temp`（`:219`）——**58.0°C（580，十分之一摄氏度为单位）电池温度阈值，触发"高温下强制切换充电状态"**，这是一条明确的JEITA风格温度保护日志，但具体"强制切换到什么状态"（停充/降流/涓流）strings层面看不出来，只能确认阈值=58.0°C和动作类别="force charging state"。
  - `battery_chg_get_max_charge_cntl_limit`/`battery_chg_set_cur_charge_cntl_limit`/`battery_chg_get_cur_charge_cntl_limit`（`:485-487`，对应结构体方法`:1191-1195`）——充电控制限制（charge control limit）的get/set/get-max三个接口，这正是6.3.2节提到的"`charge_control_limit`这个sysfs节点此前没找到写入方，现在找到了"：**写入方就是这个内核模块自己**（`qti_battery_charger_main.ko`通过`battery_chg_set_cur_charge_cntl_limit`写`battery_psy_set_charge_current`），不是micharge-service或health HAL。
  - 另有`POWER_SUPPLY_HEALTH_OVERHEAT`/`POWER_SUPPLY_HEALTH_WARM`/`POWER_SUPPLY_HEALTH_COOL`/`POWER_SUPPLY_HEALTH_COLD`等标准Linux power_supply健康状态枚举（`:200-213`），属于标准Android电池健康上报协议本身自带的常量，不是小米自定义的"80%保护"。
- **没有找到的**：任何"80%"、"health cap"字面量，或具体mA/mV数值常量（thermal_fcc_ua的实际数值表是从设备树`qcom,thermal-mitigation`读入的运行时数据，不在.ko的静态字符串里，本次没有单独把这个DT属性的值从dtb里抠出来核对）。
- 结论：**看了，有明确证据**。这个模块实现了(a) 按thermal level分级限流的FCC表（`thermal_fcc_step`/`thermal_fcc_ua`，具体mA数值未读到）、(b) 58.0°C电池温度触发"强制充电状态切换"（`POWER_SUPPLY_PROP_TEMP...over 580`，具体切换成什么状态未读到）、(c) `charge_control_limit`的实际写入方就是它自己（`battery_chg_set/get_cur_charge_cntl_limit`）。这是第6.3.3节"未排查范围"里唯一证实"软性充电功率限制"确实存在的二进制，但没有找到"电池健康80%上限"的字面证据——`charge_control_limit`接口是否被上层设成80%，取决于是谁调用`battery_chg_set_cur_charge_cntl_limit`传入什么值，这个调用方（很可能是上面7.B.1节的micharge-service或更上层framework）本次仍未定位。

  **补充（2026-12-24，IDA Hex-Rays 反编译 + 设备树数值核对，详见 `analysis/reports/perf_cleanup/miuibooster_temp_state_findings.md` 第4节，纯信息记录，不是清理目标）**：(a) 的具体数值已取得——`trippoint_charginghal_out/dtb/dtbo.img.fdt0~3.dts`（4个overlay一致）的 `qcom,thermal-mitigation` 属性给出15档真实FCC值（µA转mA）：**3400/3200/3000/2800/2600/2400/2200/2000/1800/1400/1200/1000/800/450/385 mA**，另有后备步长 `qcom,thermal-mitigation-step`=500mA（数组缺失时的均匀级差回退值，本机固件用的是上述完整15档数组）；该模块通过 `devm_thermal_of_cooling_device_register` 注册成标准 Linux cooling device（class=`qcom-battery`），15级的切换由某个 thermal zone 的 cooling-map 驱动，但本次可用的 dts 素材里该 overlay fragment 的 target 未解析（`0xffffffff`），未能定位具体是哪个 zone。(b) 的触发阈值58.0°C已二次确认，但因为这是未链接的 `.ko`（ET_REL 可重定位文件），IDA 对 `.text`→`.rodata.str` 字符串引用的重定位未解析，无法用常规"找字符串引用者"的方法定位到具体切换成什么状态的代码，仍是未知。(c) 维持原结论不变。

#### 7.B.6 `charger-ulog-glink.ko`（内核充电驱动模块，28576字节，未strip）

- 命中关键词：`charg`（`charger_ulog`/`charger_ulog_glink`等自身模块名和日志函数名）。
- 核实结果：全部24行strings（见`charger-ulog-glink.ko.strings.txt:1-24`）都是"ulog"（内核态环形日志缓冲）本身的初始化/配置/debugfs相关字符串（`charger_ulog_init`、`Error in creating charger_ulog`、`Couldn't set log_level`等），**没有任何温度、电流、电压、限制阈值相关内容**。
- 结论：**看了，没有**。这是纯日志基础设施模块（给`qti_battery_charger_main.ko`等提供ulog/debugfs日志能力），不包含充电决策逻辑。

#### 7.B.7 `charger_diag.cfg`（224字节小文件）

- `file`命令识别为纯`data`（非文本），`charger_diag.cfg.hits.txt`为空（对全部关键词清单均无命中），`charger_diag.cfg.strings.txt`只提取出2字节不可读乱码（`charger_diag.cfg.strings.txt:1`）。
- 结论：**看了，没有可读内容**。224字节大概率是二进制结构体（非ASCII配置），strings工具提取不出任何有意义的字符串，无法判断内容，但可以确认它不是一个明文配置文件，不包含可直接读出的限充数值。

#### 7.B.8 任务B总结

| 文件 | 有无软性充电限制证据 | 具体发现 |
|---|---|---|
| `vendor.xiaomi.hardware.micharge-service` | **疑似有，但无具体数值** | 只有转发用sysfs路径名（`charge_control_limit`/`wlscharge_control_limit`/`night_charging`/`quick_charge_type`），无阈值常量 |
| `android.hardware.health-service.qti` | **没有**（"health"是HAL自身名字，误报） | 只读上报`current_max`/`voltage_max`，无写入限制逻辑 |
| `android.hardware.usb-service.qti` | **没有** | hits.txt为空，无关键词命中 |
| `android.hardware.usb.gadget-service.qti` | **有USB-PD标准限电协议，非JEITA/电池健康** | `limitPowerTransfer`+`restrict_cur`/`restrict_chg`，对端协商用，非温度分区限流 |
| `qti_battery_charger_main.ko` | **明确有，机制已确认，具体mA/mV/80%数值未读到** | FCC分级限流表`thermal_fcc_step/ua`、58.0°C强制切换充电状态、`charge_control_limit`真正的写入方 |
| `charger-ulog-glink.ko` | **没有** | 纯日志基础设施模块 |
| `charger_diag.cfg` | **无法判断**（非文本二进制，224字节无可读字符串） | strings为空 |

**回答owner的问题**：这7个此前完全没查过的二进制里，**确实存在"软性充电功率/速度限制"的证据，集中在`qti_battery_charger_main.ko`这一个内核模块**——按thermal分级的FCC（快充电流）限流表，以及58.0°C电池温度触发的强制充电状态切换。`charge_control_limit`这个sysfs节点（6.3.2节遗留问题）的真正写入方现已确认就是这个模块。但本次**没有找到"电池健康80%上限"这个具体数值或字面量**——如果这个产品确实有80%健康充电保护，它要么是(a) 由上层（micharge-service或framework）调用`battery_chg_set_cur_charge_cntl_limit`时传入80这个参数（调用方未定位），要么(b) 走的是`qcom,thermal-mitigation`设备树属性表（本次未从dtb里单独抠出具体数值），不是.ko文件自身字符串里写死的常量。其余5个文件（health/usb/usb.gadget/charger-ulog/charger_diag.cfg）**已查，均未发现独立于温度安全线之外的软性充电限制证据**，其中usb.gadget命中的是标准PD协议限电、health命中的是只读上报、其余3个要么证据为空要么内容不可读。

**OWNER 2026-12-24 最终决定：快充限流维持原样，不清理。** 理由：这套15档FCC限流表（3400→385mA）和58°C强制切换保护的是电池化学安全/寿命，跟本文档其余清理项（CPU/GPU/刷新率温度门槛过于保守的"体验调校"）性质完全不同，不是同一类"可以放心去掉的软性限制"。另外这套机制刻在设备树（`qcom,thermal-mitigation` DT属性），不是普通用户态conf/XML，这个项目目前完全没有DTB/DTBO编辑工具链，改错有直接无法开机的风险，比目前碰过的任何用户态文件都更底层、更危险。综合"收益性质不同"+"风险层级不同"两点，不纳入本轮性能云控清理范围。

---

#### 7.A.8 删除 mi_thermald 后"硬件级独立电池保护兜底"假设的核实（2026-12-25 追加，owner 决定彻底删除 mi_thermald 后的专项复核，IDA Hex-Rays 对 `qti_battery_charger_main.ko` 新增函数反编译 + 全仓库 DT/字符串核对，未执行任何改动）

**背景**：7.A.7 节已确认，`mi_thermald` 的 `[MONITOR-BAT]` zone 是本机固件里**唯一**会主动把 `qti_battery_charger_main.ko` 注册的 `"battery"` cooling device 推向降档（15级FCC表，3400→385mA）的软件路径，删除 `mi_thermald` 后这条"按电池温度主动降低快充电流上限"的链路会永久停在最高档（3400mA）。owner 决定接受这个取舍，前提假设是：**存在独立于AP侧一切软件（含mi_thermald）之外的硬件级保护**（BMS/fuel-gauge IC 自身保护电路，和/或充电IC自身的硬件级过温/过压/过流保护），仍能在这条软件降档路径永久失效的情况下防止真实的电池损坏或热失控风险。本节专门核实这个假设在本机固件证据里是否成立。

**1. 充电IC/BMS身份核实**

- PMIC 侧 VADC（模数转换）节点（`dtbo.img.fdt0~3.dts` 4个overlay一致，`qcom,spmi-vadc`框架下）逐一列出的热敏/电压采样通道：`bat_therm`/`bat_therm_30k`/`bat_therm_400k`（电池本体热敏，三种分压比变体）、`bat_id`（电池ID电阻）、`chg_temp`、`charger_therm`、**`smb1390_therm`**（reg=`0x0e`）、`usb_in_i_uv`/`usb_in_v_div_16`、`vbat_sns`、`chg_sbux`、`mid_chg_div6`、`pm7250b_usb_conn_therm`。`smb1390_therm`+`pm7250b_usb_conn_therm`两个命名直接点出了两颗实际芯片：**SMB1390**（高通并联快充电荷泵IC，行业公开型号，常见于骁龙快充方案的"第二充电器"）和**PM7250B**（提供这组VADC通道的伴侪PMIC）。
- `bundle_boot/vendor_boot/vendor_ramdisk00/lib/modules/modules.alias` 还命中 `qcom,smb2351`（绑定到通用 `qcom_spmi_pmic` 驱动做芯片识别/rev-id匹配，不是独立.ko），`qcom,pm7325`/`qcom,pm7325b`/`qcom,pm8550`/`qcom,pm8550b`/`qcom,pm8550ve`/`qcom,pm8550vs` 等PMIC家族GPIO别名——综合判断本机是高通新一代"PMIC+ADSP"架构（pm7325/pm8550系列主PMIC族 + PM7250B伴侣PMIC做热敏ADC + SMB1390做快充电荷泵 + smb2351相关的主开关充电芯片）。
- **没有找到独立的fuel-gauge/BMS芯片型号字符串**：全仓库搜索 `qcom,fg-gen4`、`qcom,fg`、`bq27`/`bq28`、`max1726`等常见型号/兼容字符串均为0命中；也没有找到独立的 `smb1390.ko`/`smb5.ko`/`fg-gen4.ko` 等Linux原生驱动模块（`qti_battery_charger_main.ko.MISSING.txt`等只有这一个充电相关.ko被提取）。这与7.A.7节已确认的架构一致：**本机"电量计/充电决策"功能不是一个独立Linux内核驱动在管，而是跑在ADSP（高通音频/传感器协处理器）上的充电固件**，`qti_battery_charger_main.ko` 只是一个通过 `pmic_glink` IPC（opcode `0x10000800A`族）向ADSP收发请求/响应的"哑"RPC桩——本节用IDA新反编译了 `battery_psy_get_prop`：**任何power_supply属性（含`POWER_SUPPLY_PROP_HEALTH`）的读取，内核模块自己都不计算，而是组装一条消息调用`battery_chg_write()`发给ADSP，再从`battery_chg_callback()`填好的响应缓冲区里取值**——`battery_chg_callback`本身也只是按ADSP返回的opcode做消息分发（`queue_work`/`power_supply_changed`/`pm_wakeup_dev_event`），**全模块没有一次`request_irq`/`devm_request_irq`调用**，即没有任何来自充电硬件的中断是由这个Linux模块直接处理的。

**2. 是否存在独立于`qcom,thermal-mitigation`软件表之外的硬件保护证据**

- **没有找到 `qcom,jeita` 前缀的DT属性**：对所有已提取的 `dtbo.img.fdt0~3.dts`、`vendor_boot_dtb.fdt0~10.dts`（3个ART批次全部复核）全文搜索 `qcom,jeita`，**0命中**。本机DT里没有暴露标准高通JEITA充电电流/电压分区表。
- **没有找到独立于`"battery"` cooling device之外、直接接到内核冷却设备框架的第二条充电侧硬件热故障中断/GPIO**：和CPU侧`bcl@1d00`/`qcom,bcl-v5`硬件比较器那种"DT里有独立节点+独立中断名+独立内核驱动"的证据形态不同，充电侧**没有**找到对应的"charger-thermal-fault"类中断名（搜索`interrupt-names`全文，命中的充电相关项只有`"eoc-int-en-set"`——End-Of-Charge中断，是正常充满检测，不是故障/过温中断）。
- **但确实找到几条结构性的、独立于mi_thermald的证据**（虽然不是DT可见的硬件中断形态）：
  - `qcom,shutdown-voltage`（`qti_battery_charger_main.ko.strings.txt:180`，配套`shutdown_volt_mv`字段）——一个由DT配置、传给ADSP的硬件式欠压关机电压阈值，和UVLO语义一致，运行时机制在ADSP侧，不依赖mi_thermald或任何AP用户态进程。
  - `battery_charger_shutdown_req_msg`（`:1180`，配套`3BATTERY_CHG: %s: start adsp shutdown`/`0BATTERY_CHG: %s: Initiating a shutdown in 100 ms`日志）——**消息方向是ADSP主动推给AP**（"shutdown_req"，不是AP轮询后发指令），说明ADSP侧的充电固件本身具备主动发起关机请求的能力，这条链路的触发条件完全在ADSP固件内部，和mi_thermald是否存在无关。
  - `POWER_SUPPLY_HEALTH_WATCHDOG_TIMER_EXPIRE`、`POWER_SUPPLY_HEALTH_SAFETY_TIMER_EXPIRE`、`POWER_SUPPLY_HEALTH_OVERHEAT`、`POWER_SUPPLY_HEALTH_OVERVOLTAGE`、`POWER_SUPPLY_HEALTH_OVERCURRENT`（`:1081-1092`，标准Linux power_supply健康枚举全集）——结合上面"get_prop全部round-trip到ADSP"的反编译结论，这些健康状态**是ADSP固件自己判定并上报的**，不是Linux内核或mi_thermald计算出来的。safety-timer/watchdog-timer是充电IC固件层常见的"充电超时/没有进展就停充"自保护，按架构应独立运行于ADSP自己的控制循环里。
  - `ship_mode_type`枚举区分`SHIP_MODE_PMIC`和`SHIP_MODE_PACK_SIDE`（`:1077-1078`）——`PACK_SIDE`字面意思是"电池包侧"，暗示电池本体可能带有自己的保护/计量电路，是另一层独立性线索，但本仓库没有进一步的电池包侧IC型号或寄存器证据。
  - `moisture_detection_en`/`moisture_detection_status`（USB-C CC脚积水检测）——性质不同（防水损不防热），但证明这颗充电IC确有不经过mi_thermald的独立硬件安全特性类别存在。

**3. 关键问题的直接回答**："是否存在一条独立于`qcom,thermal-mitigation`软件表、直接接入内核冷却设备/电源框架的第二条充电侧硬件热故障通路"——

**本仓库现有证据下的回答是：架构上非常可能存在，但看不到寄存器/中断级别的直接证据，因为这条逻辑整体运行在ADSP固件里，而不是在AP内核/设备树的可见范围内。** 这和CPU侧`bcl@1d00`那种"DT节点+中断名+内核驱动全部在AP侧、可以直接反编译confirm"的情况不是同一种可验证性——不是"确认不存在"，而是"这类保护如果存在，大概率是以ADSP固件内部逻辑的形式存在，而ADSP固件本身没有被提取/反编译进本仓库，无法进一步验证触发阈值、具体动作（停充/降流/切断MOSFET）"。

**结论（本节核心交付物）—— 判定：PARTIALLY CONFIRMED（部分确认，找到了确凿的"架构性独立"证据，但不是owner设想的"DT可见的硬件中断"那种形态）**

- **确认的部分**：`qti_battery_charger_main.ko`反编译证实，本机的电池/充电"决策权"从一开始就不在AP侧（不在Linux内核、更不在mi_thermald这个用户态daemon手里）——它只是一个无`request_irq`的纯IPC转发桩，真正的健康判定、安全计时器、关机电压阈值、甚至"主动发起关机请求"的能力，全部resides在ADSP侧的充电固件里，且该固件运行不依赖mi_thermald是否存活。换句话说，**mi_thermald的`[MONITOR-BAT]`zone从来都只是"锦上添花"式的、单向请求降档的外部输入，从未是ADSP充电固件自身安全判断的唯一或主要依据**——这与7.A.7节"永久停在最高档3400mA"的结论并不矛盾（那是FCC软性限流表这一级的事实），本节确认的是**在FCC软性限流表之外，还有一层由ADSP固件自主运行、不经过mi_thermald或任何AP用户态进程的充电健康/安全监控**，这层监控独立存在，删除mi_thermald不会使其失效。
- **未能确认的部分**：(a) 没有找到`qcom,jeita`前缀DT属性，不能证明本机启用了高通标准JEITA硬件分区限流表；(b) 没有找到独立于`"battery"` cooling device之外、挂在内核冷却设备框架上的第二条充电热故障中断/GPIO（owner设想的、和BCL同构的那种证据形态）；(c) ADSP固件二进制本身未被提取/反编译，`POWER_SUPPLY_HEALTH_OVERHEAT`等状态具体在什么温度/电压/电流阈值触发、触发后具体执行什么动作（降流/停充/硬件断开MOSFET），本仓库现有证据**看不到数值**，这部分是**INCONCLUSIVE（非"确认不存在"，而是"这类信息正常就应该在ADSP固件或充电IC模拟电路里，不会出现在AP侧DT/内核源码/.ko字符串表的可解析范围内"）**——和此前PMIC UVLO/OCP问题的处理方式一致：不能因为在AP侧材料里找不到，就倒推"硬件层没有这个保护"。
- **给owner的直接可执行结论**：删除`mi_thermald`后，"按VIRTUAL-SENSOR综合温度降低快充电流上限"这一条软件链路会永久失效（7.A.7节结论不变），**但这不等于"电池/充电完全没有任何独立安全网"**——本仓库的证据支持"存在一层架构上独立、运行在ADSP固件里、不依赖mi_thermald的充电健康监控"，这层监控大概率（基于对高通这一代"充电决策上移到ADSP"平台的通用认知，而非本仓库直接证据）包含了某种形式的过温/过压/过流/安全计时器保护，但本仓库**拿不出具体的触发温度数值或寄存器级证据**，无法做到像BCL那样"CONFIRMED"级别的证实。是否接受这个"架构性独立但数值未知"的保护水平作为彻底删除mi_thermald的前提，**仍需owner自行权衡**，本节不代为决策，仅交付证据链。

---
