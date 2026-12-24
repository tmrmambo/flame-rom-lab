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
