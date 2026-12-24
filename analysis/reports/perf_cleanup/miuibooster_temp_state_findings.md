# miuibooster / TEMP_STATE / 充电模块 深入二进制分析（2026-12-24）

状态：**调查结论，未执行任何改动**。对应 `analysis/PERF_BASELINE_DRAFT.md` 第4节第2、4项的遗留问题，以及新增第4项（充电模块具体数值，纯记录不涉及清理）。方法：`local_exec` 做文件/git工作；IDA（headless idalib, Hex-Rays反编译）对 `bin_mi_thermald`、`/system_ext/xbin/miuibooster`、`qti_battery_charger_main.ko` 做二进制分析；`jadx` 产出（`jadx_src/MiuiBooster/`，沿用项目既有 `ci/unpack_jadx6.py` 批处理产出路径/命名约定，未重新 jadx）做 `MiuiBooster.jar` 分析。本报告合并/取代本机之前一次后台尝试（commit `fed35156`）产出的同名文件的前两节内容，并新增第4节（充电模块）。未修改任何 `thermal-*.conf`、未碰 `keys/`、未执行任何 patch。

---

## 1. `mi_thermald` TEMP_STATE 阶梯绑定的真实 device —— 已证实为纯状态输出节点，不是 cpufreq 限频设备

**结论（置信度：高，二进制级直接证据链）**：TEMP_STATE 绑定的 device 是 `/sys/class/thermal/thermal_message/temp_state`，一个纯粹的"写入状态分类值"的 sysfs 节点，**不是** CPU/GPU cpufreq 限频设备，也不是 `cpu_limits`/`cpu_nolimit_temp` 这两个字符串所属的设备（那两个属于完全不同的、专门给 per-CPU 核心用的设备）。

### 1.1 证据链（函数地址均取自 `thermal_out/bin/bin_mi_thermald`）

1. **`parse_config_item`（0x8bc0）**：conf 文件逐行解析成枚举，`"device"` 关键字 → 枚举值 3（`strncmp(a1,"device",...)`）。
2. **`load_config`（0x7618）**：读到枚举值3（`case 3:`）时，把 `device` 这一行的值当作**字符串**（用 `+` 分隔支持多设备名），存进当前 zone 结构体的字符串数组指针（偏移 `+17`×8），此时只是存名字字符串，**没有解析成具体设备结构**。
3. **`get_tdi_info`（0xbf98）**：`strcmp` 遍历全局链表 `tdi_head`（thermal device info 链表），按**名字字符串**精确匹配，返回匹配到的 device 结构体指针——这就是"配置段名字符串 → device 结构体"绑定发生的地方。
4. **`devices_init`（0xc7e4）→ `generic_devices_init(0)`（0xc1a0）**：打开并解析 `/vendor/etc/thermald-devices.conf`（**明文，未加密**，已在 `bundle/tree/vendor/etc/thermald-devices.conf` 核对），文件内容：
   ```
   #temp_state
   [
   name:temp_state
   path:/sys/class/thermal/thermal_message/temp_state
   def_target:0
   select_higher:1
   ]
   ```
   对比同文件里的 `gpu`/`battery` 段（只有 `cooling_name`，没有 `path`，走 `scan_cooling_device`（0xdb34），真正绑定到 `/sys/class/thermal/cooling_device*` 下按名字找到的 cpufreq/GPU cooling device），`temp_state` 段**明确只有 `path`，没有 `cooling_name`**——这是"纯 sysfs 写入设备"和"cpufreq cooling device"两类设备在 conf 语法层面的分野。
5. **`generic_devices_init`** 把 `temp_state` 段的 `path` 用 `__open_2(path, O_RDWR)` 打开，fd 存入新建的 device 结构体 **偏移 `+64`**；并把 device 结构体 **偏移 `+72`（即第9个QWORD，`v6[9]`）设成函数指针 `generic_set_level`**——这正是题目描述里提到的 `*(device+72)` 回调位。新建的 device 结构体挂入全局链表 `tdi_head`（与 `get_tdi_info` 的查找目标一致）。
6. **`select_device_target`（0xbedc/0xbed4）**：确认调用约定——`v15 = *(void(**)())(a1+72); *(DWORD*)(a1+84)=v7; v15(a1);`，即把算出的目标值写进 device 结构体 `+84`，再调用 `+72` 处的回调，入参就是 device 自身。TEMP_STATE 的回调是 `generic_set_level`。
7. **`generic_set_level`（0xd458）**：`snprintf("%d", *(a1+84))` 然后 `write(fd=*(a1+64), buf, len)`——**纯粹把整数格式化成 ASCII 写进 sysfs 节点**。唯一的特殊分支是设备名等于 `"battery"`/`"wireless_charge"` 时做百分比取模，**没有任何写 `scaling_max_freq`/`scaling_boost_frequencies` 或其他 cpufreq 节点的代码路径**。

### 1.2 与 cpu_limits / cpu_nolimit_temp 的区分（确认是另一套设备，与 TEMP_STATE 无关）

- `cpu_limits`（`/sys/class/thermal/thermal_message/cpu_limits`）字符串出现在 `devices_init`（0xc7e4）为**每个 cpuN 核心**单独创建的 device 结构体里：先尝试 `__open_2("/sys/class/thermal/thermal_message/cpu_limits", O_RDWR)`，成功则绑定回调 `thermal_cpu_set_level`（写入格式 `"%s %d"`，带设备名前缀，写进全核共用的同一个 `cpu_limits` 节点，由其他组件按名解析分发），失败则退回绑定 `std_cpu_set_level`（直接写 `/sys/devices/system/cpu/cpu%d/cpufreq/scaling_max_freq`）。
- `cpu_nolimit_temp` 是另一套独立机制：由专门的监听线程（`inotify` 监听该节点被写入后回读解析）处理，和 TEMP_STATE 的注册/派发路径没有交集。
- 这些都是**独立于 TEMP_STATE 之外的另一组 device 实例**（名字是 `cpu0`/`cpu1`/.../`cpuN`，不是 `temp_state`），`thermald-devices.conf` 里也完全没有名为 `cpu_limits` 的段。TEMP_STATE zone 的 conf 段（`[*-MONITOR-TEMP_STATE] device temp_state`）绑定的只会是名字精确等于 `temp_state` 的那个 device 实例，即上面 1.1 节证实的纯 sysfs 状态输出设备。

**最终回答 owner 的问题**：TEMP_STATE 的"device"是 **(a) `/sys/class/thermal/thermal_message/temp_state` 这个纯状态/分类输出节点**，不是 (b) 任何直接写 CPU/GPU cpufreq 限值的设备。`cpu_limits`/`cpu_nolimit_temp` 是另一套只服务于 per-CPU 核心 zone 的设备，和 TEMP_STATE 在配置文件和代码路径上都完全不相交。这与 `PERF_BASELINE_DRAFT.md` 第6.2.3节已经从 PowerKeeper Java 侧反推出的结论（"temp_state 是纯状态输出，被 PowerKeeper 读取后驱动刷新率锁 60Hz"）在二进制层面完全吻合、互相印证。

---

## 2. `/system_ext/xbin/miuibooster` 是否真的写 cpufreq 硬限频 —— 否，只读不写，只作为性能 boost 请求能否批准的"门槛参考值"

**结论（置信度：高）**：miuibooster 原生二进制**从未写入** `scaling_max_freq` 或任何 cpufreq 限频节点。`framepredict_dynconfig.xml` 的 `<thermal><trig temp="..." big="..." pri="..." glv=".../></thermal>` 表，被 `DynamicFrameRescueConfig`（C++ 类）解析成 `map<int temp, vector<int>{big,pri,glv}>`，只是用来判断"当前频率是否已经被压得比这个温度档该有的水位更低"，从而决定要不要批准一次"FrameRescue"（帧率保护/性能急救）升频申请——真正的频率动作全部委托给高通闭源的 `libqti-perfd-client.so`（perf-lock/perf-hint IPC），miuibooster 自身没有任何直接写 cpufreq 文件的代码路径。

### 2.1 证据链

1. **`DynamicFrameRescueConfig::parseThermalConfig`（0x42428）**：确认解析 `<thermal>` 下的 `<trig temp=".." big=".." pri=".." glv=".."/>`，存进 `std::map<int, vector<int>>`（key=温度，value=[big,pri,glv]），字符串常量 `"temp"`/`"big"`/`"pri"`/`"glv"` 直接出现在反编译结果里。
2. **`DynamicFrameRescueConfig::getAppScheduleFreqDur`（0x4357c）**：按当前温度在这张表里取最近的两个温度档做 clamp（`min()`取较保守值），结果写进输出参数（`[bigLimit, priLimit, glv]`）。
3. **`android::BoostCenter::scalingMaxFreq`（0x35e34）**：`__open_2(path, 0)`（flag=0=**O_RDONLY**）+ `read()`——**只读**当前 `/sys/devices/system/cpu/cpu%d/cpufreq/scaling_max_freq`，全二进制范围内没有任何地方以写模式打开这个文件。
4. **`android::FrameRescueCenter::intelligentSchCPUNew`（0x39074）**：拿 `scalingMaxFreq()`（只读到的当前系统频率上限 `v12`/`v13`）去跟 `getAppScheduleFreqDur` 算出来的 `bigLimit`/`priLimit`（`v11`/`v10`，即 framepredict 表里的 big/pri 值）比较：
   - 若当前系统频率上限 **已经 ≤** 表里的 big/pri 限值，打印 `"[CPU]frame rescue: fail scaling_max_freq_big=%d, scaling_max_freq_pri=%d, bigLimit=%d, priLimit=%d"` 并放弃本次 boost（系统本身已经比 framepredict 限制得更紧，不需要/不能再 boost）。
   - 若当前系统频率上限 **高于** 表里的限值，才调用 `BoostCenter::perfLockAcquire(...)`，用 `min(当前频率, big/pri限值)` 发起一次**临时性能提升请求**，交给高通 perf HAL 决定如何升频。
5. **真正执行性能动作的出口**：`perfLockAcquire`/`perf_hint_hc`/`perf_hint_hg`/`perf_hint_hs`/`perf_hint_hddr` 等方法（字符串证据：`libqti-perfd-client.so`、`"perf_hint_hc_QCOM start"`、`"perfLockAcquire_QCOM end, lock_handle:%d"`、`"cancelHighFreq, perflock release, uid %d perf_handle %d index %d"`）全部通过动态加载的 **`libqti-perfd-client.so`**（高通标准 perf-lock/perf-hint 客户端库）对 perfd 守护进程发起 IPC 请求，这是典型的**升频(boost)请求接口**，不是"写死频率上限"的降频/限频接口。`BoostCenterQcom::initCpuFreqLevelValue` 按 SoC id 查一张静态"等级→实际频率"映射表，把 `requestCpuHighFreq(uid, level, timeoutms)` 的 `level` 换算成具体频率传给 perf-lock IPC，和 XML 里的 `big`/`pri` 是两条不同的数据路径（分别对应"主动请求升频"与"framepredict被动限速参考"两种场景，都不直接写 cpufreq 文件）。
6. `intelligentSchGPUNew` 走的是同一套"读 GPU 当前 freq 上限 → 和 thermal 表比较 → 决定要不要发起 boost 请求"模式，命名和调用结构与 CPU 版完全对称。

**最终回答 owner 的问题**：`framepredict_dynconfig.xml` 的 25°C 起步频率天花板表，**不是**一张直接执行的硬限频表，而是给"要不要对某个 App 发起短时性能加速（perflock boost）"这件事设的一个**保守上限参考值**——如果系统本身（由 mi_thermald/kernel cpufreq governor 等其他机制）已经把频率限得比这张表更低，miuibooster 什么都不做；只有系统频率空间还有余量时，miuibooster 才会申请一次不超过这张表限值的 boost。**清空/拉高这张表本身不会直接解除任何硬限频**，它的实际效果取决于 mi_thermald/kernel 侧真正写频率文件的那些机制（已在第1节和 PERF_BASELINE_DRAFT 1-2节覆盖）。把这张表拉满（如 PERF_BASELINE_DRAFT 第5节方案3所述）是安全的、不会误伤硬件安全线，但也不要指望它能解除别处设的限频。

---

## 3. `MiuiBooster.jar` 的角色 —— 纯 Java 端 Binder 客户端 / Boost 请求 API，不包含任何限频逻辑

`jadx_src/MiuiBooster/` 已由项目既有 jadx 批处理流程解包（沿用 `ci/unpack_jadx6.py` 的产出路径/命名约定，与其余 70+ 个包一致），无需重新 jadx，直接读取 10 个 `.java` 源文件即可。

- `com.miui.performance.MiuiBooster`（主类，`TAG="MiBridge"`）：构造函数里 `ServiceManager.getService("miuiboosterservice")` 拿到 Binder，`IMiuiBoosterManager.Stub.asInterface(...)` 转成 AIDL 接口代理。
- 暴露的 API 全部是**请求/取消式**的升频动作：`requestCpuHighFreq(uid,level,timeoutms)`/`requestGpuHighFreq`/`requestDdrHighFreq`/`requestVpuHighFreq`/`requestBindCore`/`requestThreadLevelPro`/`requestThreadPriority`，以及对应 `cancelXxx`；另有 `registerThermalEventCallback`（监听"热等级变化"事件回调通知，是**下行通知**，不是上行限频指令）、`getSystemState`、`checkPermission`（基于 VAID + uid 的权限校验）。方法体里全部是 `this.sMiuiBoosterService.xxx(...)` 转发 + 日志 + 权限检查，**没有任何 File/sysfs/native 调用**。
- `requestCpuHighFreq` 的 `level` 参数形态，与第2节 native 侧 `BoostCenterQcom::initCpuFreqLevelValue` 的"SoC等级→频率"映射表完全对应——印证这是其他 App/系统组件（PowerKeeper、游戏SDK等）申请性能提升的框架层入口，真正执行在 `miuiboosterservice`（即 native `miuibooster` 守护进程，第2节已反编译确认其内部 `FrameRescueCenter`/`BoostCenter`/`DynamicFrameRescueConfig` 逻辑）一侧。
- **结论**：`MiuiBooster.jar` 本身只是"给三方/系统 App 用的 Java boost 请求 API + Binder 转发胶水代码"，**不读取、不解析 `framepredict_dynconfig.xml`**，也不包含任何限频判断逻辑。`MiuiBooster.jar` 与原生 `miuibooster` 是同一套 boost 机制的 Java 端 API 外壳 + native 实现，二者不是互相竞争/重复的两套机制，而是**一套机制的两个层**——对应任务说明里更正的"实际是两个产物（.jar + 原生ELF），不是一个"的结论。清理 native miuibooster 的相关逻辑或禁用其服务注册会让 jar 这层 API 自然变成空调用，不需要对 jar 本身单独做改动。

---

## 4. 充电内核模块 `qti_battery_charger_main.ko` 的具体数值（纯信息记录，非清理目标）

延续 `PERF_BASELINE_DRAFT.md` 第7.B.5节已确认的"存在机制但未读到具体数值"的缺口，本次用 IDA 反编译 + 设备树数值核对，拿到了**真实数字**：

### 4.1 按 thermal level 分级的 FCC（快充电流）限流表 —— 真实数值

来自 `trippoint_charginghal_out/dtb/dtbo.img.fdt0~3.dts`（4个 overlay fragment 数值完全一致）的 `qcom,thermal-mitigation` 属性：

```
qcom,thermal-mitigation = <0x33e140 0x30d400 0x2dc6c0 0x2ab980 0x27ac40 0x249f00
                            0x2191c0 0x1e8480 0x1b7740 0x155cc0 0x124f80 0xf4240
                            0xc3500 0x6ddd0 0x5dfe8>;   // 单位：微安(uA)
```

换算成 mA，按数组顺序（level 1 → level 15，数值单调递减）：

| Level | 电流限值 |
|---|---|
| 1 | 3400 mA |
| 2 | 3200 mA |
| 3 | 3000 mA |
| 4 | 2800 mA |
| 5 | 2600 mA |
| 6 | 2400 mA |
| 7 | 2200 mA |
| 8 | 2000 mA |
| 9 | 1800 mA |
| 10 | 1400 mA |
| 11 | 1200 mA |
| 12 | 1000 mA |
| 13 | 800 mA |
| 14 | 450 mA |
| 15 | 385 mA |

另有 `qcom,thermal-mitigation-step = <0x7a120>` = **500 mA**，是数组属性缺失时驱动用来按"额定FCC ÷ step"均匀生成分级表的后备步长（`battery_chg_probe`，0x3070，反编译确认：若 DT 没有 `qcom,thermal-mitigation` 数组，就退化成用 `thermal-mitigation-step` 计算出的均匀级差表；本机固件实际用的是完整的15档非均匀数组，上表即为生效值）。

**哪一级在什么时候生效**：`battery_chg_probe` 把该模块通过 `devm_thermal_of_cooling_device_register(..., battery_tcd_ops)` 注册成一个标准 Linux 内核 **cooling device**（`class=qcom-battery`）。按 Linux thermal framework 惯例，级别切换（`set_cur_state`）由某个 thermal zone 通过 cooling-map 驱动（温度→level索引），不是这15档数组自己带温度断点。本次在 `dtbo.img.fdt0~3.dts` 里这条属性所在的 overlay fragment target 是未解析的 `0xffffffff`（符号表未关联到具体节点路径），**没能在本次可用的 dts 素材里定位到是哪个具体 thermal zone 的 cooling-map 驱动这15级切换**——这是一个新的、范围明确的遗留问题，供后续若需要再查（不影响已拿到的"15级电流数值表本身是真实值"这个结论）。

### 4.2 58.0°C 电池温度强制切换充电状态 —— 触发阈值已二次确认，具体切换成的状态本次仍未能从 Hex-Rays 定位

- 字符串证据（`qti_battery_charger_main.ko.strings.txt:218-219`，与7.B.5节一致）：
  ```
  3BATTERY_CHG: %s: POWER_SUPPLY_PROP_TEMP is %d, over 580
  6BATTERY_CHG: %s: battery force charging state during high temp
  ```
  **580 = 58.0°C**（十分之一摄氏度单位），两条日志紧邻，确认触发条件是电池温度 >58.0°C。
- **本次新尝试**：用 Hex-Rays 反编译 `battery_chg_probe`/`battery_chg_callback`/`battery_chg_check_status_work`/`battery_chg_update_usb_type_work`/`generate_xm_charge_uvent` 等全部候选函数，试图定位这两条日志的直接调用点和随后的具体动作（硬停充/切涓流/别的）。**未能成功**：这个 `.ko` 是未链接的可重定位目标文件（`ET_REL`），IDA 对 `.text`→`.rodata.str` 的字符串引用重定位未能自动解析（`ida_xref.get_first_dref_to`/`get_first_cref_to` 对这两条字符串地址均返回空），导致反编译器看到的是独立的、不带字符串实参的 `printk` 调用，无法通过"找引用这条字符串的函数"的常规方法定位。扫描了全部221个函数的反编译文本找"580"或"force"字面量，没有命中除日志字符串本身以外的目标函数。
- **结论**：阈值58.0°C和触发条件（`POWER_SUPPLY_PROP_TEMP`超过580）已二次确认（字符串+上下文一致），**具体的"强制切换"落地动作（硬停充/降到涓流/切换充电协议状态机某个状态）本次仍未能在反编译层面定位**，维持7.B.5节"动作类别未知"的结论，改善程度仅为新增了 §4.1 的完整数值表和对 cooling-device 挂载方式的确认。若后续要继续深挖，建议：(a) 用能处理内核模块重定位的工具（先 `insmod`/链接后再分析，或用 `objdump -dr` 配合 `.rela.text` 手工核对该字符串地址对应的重定位条目指向哪条指令），或 (b) 真机上 `cat /sys/class/thermal/cooling_deviceN/{type,cur_state,max_state}` 找到 `qcom-battery` 对应的 cooling device 编号后观察58°C前后 `cur_state`/`charge_control_limit` 的实际跳变。

### 4.3 `charge_control_limit` 的写入方 —— 维持7.B.5节结论不变

`battery_chg_get_max_charge_cntl_limit`/`battery_chg_get_cur_charge_cntl_limit`/`battery_chg_set_cur_charge_cntl_limit` 三个函数本次在 IDA 函数列表里确认存在，维持既有结论：`charge_control_limit` 这个 sysfs 节点的写入方就是这个内核模块自己。

---

## 结论汇总（供 PERF_BASELINE_DRAFT.md 回填引用）

| 任务 | 结论 | 置信度 |
|---|---|---|
| TEMP_STATE 绑定的 device | 纯 sysfs 状态输出 `/sys/class/thermal/thermal_message/temp_state`，不是 cpufreq 限频设备 | 高（6步二进制证据链闭环） |
| miuibooster 是否硬限频 | 否；`framepredict_dynconfig.xml` 的 big/pri/glv 只是 FrameRescue boost 请求的门槛参考值，自身只读 `scaling_max_freq` 不写；真正的性能动作走 `libqti-perfd-client.so` perf-lock IPC | 高 |
| MiuiBooster.jar 角色 | 纯 Java Binder 客户端/boost 请求 API 外壳，真实决策逻辑都在原生 miuibooster 里 | 高 |
| 充电模块 FCC 分级表数值 | 15级：3400/3200/3000/2800/2600/2400/2200/2000/1800/1400/1200/1000/800/450/385 mA（来自dtbo设备树，4个overlay一致） | 高 |
| 充电模块 58°C 强制切换的具体动作 | 阈值确认；具体动作（停充/涓流/其他）因 .ko 重定位未解析，本次仍未定位 | 中（阈值高，动作低） |

---

## 5. TTJ=95°C 软限读的是哪个温度源？—— 已反编译确认：**不是 VIRTUAL-SENSOR，是内核独立节点 `/sys/kernel/thermal/ttj`**（2026-12-24 追加）

对应 owner 待决策事项：是否可以把 `thermal-*.conf` 的降频触发点统一改到 "95000"（VIRTUAL-SENSOR 刻度）去对齐 TTJ 保护点。

**结论（置信度：高，Hex-Rays 反编译 + 完整调用链证据）**：`mi_thermald` 里和 `TTJ`/`set_ttj_config`/`/sys/kernel/thermal/ttj` 字符串相关的全部 5 处 xref，统统落在同一个函数 **`cpu_atc_enable_thread`（0x6bb0–0x6dd0）**里，且该函数**只写不读**——它不对任何温度做比较，只是把固定的配置字符串 `"TTJ 95000 95000 95000"`（或带 ATC 修正的 `"TTJ %s 95000 95000"`）**写入**内核节点 `/sys/kernel/thermal/ttj`，相当于把 95°C 这个阈值"下发"给内核自己的 TTJ 保护逻辑，真正的温度比较发生在内核态，不在 `mi_thermald` 用户态。

### 5.1 证据链

1. **字符串定位**：`TTJ %s 95000 95000`(0x1dd4)、`TTJ 95000 95000 95000`(0x2421)、`set_ttj_config`(0x26ec)、`/sys/kernel/thermal/ttj`(0x2f56)、`%s: ttj_config '%s'`(0x3770) 五个字符串的全部 xref（共10处 OFFSET 引用）都来自同一个函数 `cpu_atc_enable_thread`。
2. **`cpu_atc_enable_thread`（0x6bb0）反编译后的完整行为**：
   - `inotify_add_watch` 监听 `/sys/class/thermal/thermal_message/atc_enable` 节点的写入事件（ATC = Ambient Temperature Compensation，环境温度补偿，是和 VIRTUAL-SENSOR 完全不同的另一套机制）；
   - 节点被写入后，先 `access("/sys/kernel/thermal/ttj", F_OK)` 确认内核节点存在；
   - `__open_2("/sys/kernel/thermal/ttj", O_WRONLY)` 以**只写**方式打开；
   - 根据 `atc_enable` 标志拼出固定字符串 `"TTJ 95000 95000 95000"`（或插入一个来自 `qword_17A30` 的 `%s` 修正值），**`write()`写入**该内核节点；
   - 全程**没有任何 `read()`/比较逻辑**，没有调用任何读 VIRTUAL-SENSOR 的函数（如 `virtual_read_temp`/`find_virtual_sensor`），也没有调用 `select_device_target`/`get_tdi_info`（这两个是 1.2 节证实的、驱动 `thermal-*.conf` 各 zone 读 VIRTUAL-SENSOR 并触发降频的函数）。
3. **`qword_17A30` 的 `%s` 修正值来源**（在 `main`，0x56ac–0x6518）：`main` 启动时 `access("/sys/kernel/thermal/atc", F_OK)` 检查、`open()`、`read()` 另一个**完全独立**的内核节点 `/sys/kernel/thermal/atc`，`strtok(.., ",")` 取逗号分隔的第一个 token 存进 `qword_17A30`，日志 tag 是 `get_atc_temp_cpu`。这个值同样来自内核侧暴露的节点，**不是** `virtual_read_temp` 算出来的 VIRTUAL-SENSOR 合成值。
4. **对照：VIRTUAL-SENSOR 的计算在完全不同的函数里**——`virtual_read_temp`（0xadb8–0xafd0）：遍历 vsn（virtual sensor node）结构体里挂的多个原始传感器（对应 conf 里 `weight`/`coefficient_a` 字段），逐个加权求和、除以 `weight_sum`、再加上固定补偿量（conf 里 `compensation` 字段，即订正记录里的 +7.884°C），结果只写回 vsn 结构体自身字段（偏移 `+76`），这个值由 `get_tdi_info`/`select_device_target` 这条链路供给 `thermal-*.conf` 各 zone（SS-CPU0/SS-CPU6/MONITOR-GPU 等）使用。`cpu_atc_enable_thread` 和 `virtual_read_temp` 之间**没有任何调用关系**（反编译结果里互不出现），是两条完全独立的代码路径、读写两个完全独立的内核节点家族（`/sys/kernel/thermal/{ttj,atc}` vs 各 zone 自己的原始 sensor 节点 + conf 里的 VIRTUAL-SENSOR 算法）。

### 5.2 最终回答 owner 的问题

**TTJ=95°C 软限不读 VIRTUAL-SENSOR，是一个独立、更直接的内核态判据**：`mi_thermald` 这边做的事情只是"把 95000/95000(/95000) 这三个数字告诉内核的 `/sys/kernel/thermal/ttj` 节点"，真正拿温度去和 95°C 比较的逻辑在内核 thermal driver 里（大概率直接读芯片自身的结温传感器寄存器，和 7.A.2 节查到的 DTS `tj_cfg`/`junction-config`（GPU/NPU，95°C passive）属于同一条硬件相关链路，而不是 1.2/2.1 节里 `thermal-*.conf` 各 zone 经由 VIRTUAL-SENSOR（4路原始传感器加权+7.884°C补偿）算出来的那个合成值）。

**对 owner 待决策事项的直接影响**：**把 `thermal-*.conf` 里 SS-CPU0/SS-CPU6/MONITOR-GPU 等 zone 的降频触发点手工改成 "95000"，这个数值是在 VIRTUAL-SENSOR 刻度上的 95000（=95°C 合成值，包含 +7.884°C 补偿和4路传感器加权），和 TTJ 自己写给内核的 95000（内核态直接判据，不含该补偿/加权）不是同一把尺子**。两者数值恰好都是95000，容易造成"已经对齐 TTJsafety point"的错觉，但 VIRTUAL-SENSOR 的合成值由于叠加了 +7.884°C 的固定补偿，同一时刻的"VIRTUAL-SENSOR=95000"所对应的真实结温，很可能已经**低于**TTJ 用内核直接判据判定的95°C（即 conf 侧提前触发，更保守），也可能因为4路传感器里battery权重占33.3%、低负载下电池温度低于芯片结温，导致两者关系并不固定、不能简单做减法对齐。**结论：95000 这个数字在两条链路里不可互换，conf 侧想要"贴着TTJ的95°C硬件判据走"，没有一个简单的数值换算，需要实测 VIRTUAL-SENSOR 读数与 `/sys/kernel/thermal/ttj`/`atc` 节点真实读数的同时对照（真机验证，本次未做），而不能只是把 conf 里的数字设成 "95000" 就假定等价。**

---

## 6. BCL 被删除后，是否还有独立于软件之外的硬件欠压/过流保护？—— PMIC 层面**未在本仓库证据中找到独立 UVLO/OCP 的 DT 绑定；一般工程常识层面，这类场景极可能存在但本次未能firmware级确认**（2026-12-24 追加）

对应 owner 待决策事项：删除 `MONITOR-BCL`（软件热插拔 CPU2/3/6）之前，需要知道电池老化后如果还继续拉满电流，是否会有电路本身的保护兜底（哪怕是突然关机），还是完全没有保护。

### 6.1 已确认的硬件事实：BCL 本身确实是 PMIC 内的一个硬件比较器电路/中断源，但它触发的"响应动作"是软件/内核态的，不是自主关机电路

- `trippoint_charginghal_out/dtb/dtbo.img.fdt0.dts:1179-1186`：`pm7250b@2` 节点下的 `bcl@1d00` 子节点，`compatible = "qcom,bcl-v5"`，`interrupts = <0x08 0x1d 0x00 0x01  0x08 0x1d 0x01 0x01  0x08 0x1d 0x02 0x01>`，`interrupt-names = "bcl-lvl0", "bcl-lvl1", "bcl-lvl2"`——这是 PMIC 内一个独立的**硬件**电流/电压比较器 IP 块（"BCL v5"是高通标准 PMIC IP，监测电池电压跌落/电流过冲，越过阈值用硬件中断通知 SoC），阈值寄存器配置不在本次可读的 DT 属性里（高通 BCL IP 的具体 mV/mA 跳变点通常是 PMIC 内部寄存器配置，不在这份 dtbo 的文本属性中）。
- **关键发现：这个硬件 BCL 中断的响应路径，在内核设备树里还挂了一条完全独立于 `mi_thermald`/`thermal-*.conf` 的 cooling-map**（`dtbo.img.fdt0.dts:2648-2659`）：`pm7250b-bcl-lvl0/1/2` 这三个 trip 直接通过 Linux thermal framework 的 `cooling-maps` 绑到 `msm_gpu`（GPU 降频）、`modem_lte_dsc`/`modem_nr_dsc`（基带降速）、`cpu4_pause`/`cpu5_pause`/`cpu6_pause`/`cpu7_pause`（CPU 核心 pause）等 cooling device 上，**这条链路由内核 thermal framework 自己驱动，不依赖 `mi_thermald` 进程存活、不依赖 `thermal-*.conf` 里的 `MONITOR-BCL` 段**（后者走的是 `sensor BAT_SOC` 这个 soc 衍生指标，和这里直接用 BCL 硬件比较器中断是两条不同的信号源，7.A.3节已记录 `pm7250b-bcl-lvl0~2` trip 本身的\"温度\"字段是异常小的数值，当时已标注疑为非标准单位的电流/电压告警，现在可以确认：这些 trip 就是 BCL 硬件中断的内核封装，不是真实温度)。
- **这意味着**：即便把 `thermal-*.conf` 的 `MONITOR-BCL`(软件, sensor BAT_SOC, hotplug cpu2/3/6) 整段删除，PMIC 的 BCL 硬件比较器中断 → 内核 cooling-map → GPU/基带/CPU4-7 降速/pause 这条独立链路（如果内核侧的这几个 fragment 在真机上确实被加载生效）**依然会继续工作**，不会因为删了 `mi_thermald` 的 conf 段而消失。但这仍然是"中断驱动的软件/固件响应"（内核收到中断后主动调用 cooling device 的 `.set_cur_state`），**不是不依赖任何软件判断的纯模拟电路关断**。

### 6.2 UVLO / OCP（真正意义上、不依赖任何中断服务程序的硬件自主保护电路）—— 本仓库未找到可确认的 DT/字符串证据，该项**本次调查结果为"不确定/inconclusive"**

- 全仓库范围（`trippoint_charginghal_out/`、`bundle/tree/`、全部 `.dts`、`qti_battery_charger_main.ko` 的 strings、`charginghal/` 目录全部文件）搜索 `UVLO`/`uvlo`/`OCP`/`over-current`/`overcurrent`/`under-voltage`/`undervoltage`/`brownout`/`short-circuit` 等关键词，**零命中**（除 `qti_battery_charger_main.ko` 里一个 `POWER_SUPPLY_HEALTH_OVERCURRENT` 枚举值字符串——这是 Android `BatteryManager` health 状态上报用的软件枚举，不是硬件 OCP 电路的证据）。
- 这个"零命中"本身**不能当作"不存在 UVLO/OCP"的证据**：Qualcomm PMIC（PM6450/PM7250B/PM8010 这一类集成多路 buck/LDO 的混合信号 PMIC）的 UVLO/OCP 门限通常是**芯片流片时在模拟电路里写死，或者通过 PMIC 内部 OTP/trim 寄存器出厂配置**，这类参数按惯例**不会出现在 Linux 内核 device tree 的文本属性里**（DT 里能看到的 PMIC 相关 binding，如本次查到的 `qcom,bcl-v5`、`qcom,temp-alarm`，都是需要操作系统参与响应的、带中断上报的子系统；UVLO/OCP 这种"电路自己瞬间断电"的保护，根本不需要通知 AP/Linux，所以也没有理由出现在 DT 里）。换句话说，**DT 里找不到 UVLO/OCP 字段，符合"UVLO/OCP 是纯模拟电路、本来就不会在 DT 里暴露"的预期，既不能证实也不能证伪它的存在**。

### 6.3 一般工程常识层面的评估（**明确标注：以下是基于通用 PMIC/电源设计知识的判断，不是本仓库固件证据，不能当作已确认结论写入正式决策依据，仅供 owner 参考**）

- 以 Qualcomm PM6450/PM7250B/PM8010 这一类面向移动 SoC 的多路开关电源 PMIC 而言，按照行业惯例（这类芯片要给 AP/Modem 供电，AP 本身还没启动或已经crash时 PMIC 也必须能自保），**每一路 buck/boost 转换器通常都会在模拟前端集成独立于处理器软件的 UVLO（输入欠压闭锁）和 OCP（输出过流保护）**，这是开关电源芯片的基础安全设计，几乎不会省略。这类保护一旦触发，典型行为是**该路或全芯片立即关断**（对应 owner 描述的"突然关机"），而不是 BCL 那种"收到中断后，操作系统/内核决定如何降频"的渐进式软件响应。
- 如果此判断成立，那么：删除 `MONITOR-BCL` 这一条**软件**降频链路后，大概率的最坏情况是——电池老化内阻升高、大电流下电压跌落触发 6.1 节已确认存在的**硬件 BCL 中断 → 内核 cooling-map 降速**这一级先响应；如果电压跌得比 BCL 中断阈值还快、还低，PMIC 自身的 UVLO/OCP（若存在，基于常识判断大概率存在）会在更底层**自主断电**，表现为突然关机，但不会导致电气损伤。**但这是基于同类芯片通用设计常识的推断，本仓库没有能直接点名"这颗 PM7250B/PM6450 确实实现了 UVLO/OCP 且阈值是多少"的固件级证据**（datasheet 不在本仓库范围内，真机测试也未做）。
- **给 owner 的结论**：(1) 已确认：即使删除 `mi_thermald` 的软件 `MONITOR-BCL` 段，PMIC 硬件 BCL 比较器中断驱动的内核 cooling-map（GPU/基带/CPU4-7 降速）这一级独立保护依然在，不会被这次清理动作移除；(2) 未确认/inconclusive：是否存在更底层、完全不经过中断和操作系统的 UVLO/OCP 自主断电电路——本仓库固件证据不足以证实或证伪，只能给出"同类 PMIC 按行业惯例几乎必然具备"的一般性工程判断，供参考但不应视为与前面二进制级证据同等confidence的结论。建议：若 owner 需要更高确信度，下一步应该是查该 PMIC 具体型号（如 PM7250B）的 Qualcomm 官方 datasheet/硬件设计规范（本仓库未包含），或在真机上做可控的电池老化/大电流模拟测试观察实际断电行为（有风险，需谨慎）。
