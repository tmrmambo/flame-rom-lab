# miuibooster / TEMP_STATE 设备绑定 + framepredict 执行机制 — 调查结论（2026-12-24）

状态：**调查结论，未执行任何改动**。对应 `analysis/PERF_BASELINE_DRAFT.md` 第4节第2、4项的两个遗留问题。方法：`local_exec` 做文件/git工作，IDA（headless idalib，Hex-Rays反编译）做二进制分析，`jadx 1.5.7`（本次临时下载到 `tools/jadx/`）反编译 `MiuiBooster.jar`。

---

## 1. `mi_thermald` TEMP_STATE 区的真实绑定设备

**结论（有确凿证据）：TEMP_STATE 绑定的是 `/sys/class/thermal/thermal_message/temp_state` 这个纯状态/分类输出 sysfs 节点，不是 `cpu_limits`，不是 `cpu_nolimit_temp`，也不绑定任何 cooling_device（cpufreq）。**

### 1.1 关键证据：`thermal_out/conf/thermald-devices.conf`

mi_thermald 把"设备名→实际 sysfs 路径/cooling_device"的绑定关系外置在这个独立配置文件里（thermal-*.conf 里的 `device temp_state` 只是引用名字，不含具体路径）：

```
#temp_state
[
name:temp_state
path:/sys/class/thermal/thermal_message/temp_state
def_target:0
select_higher:1
]
```

对比同文件里的 `gpu`/`battery` 条目：

```
[
name:gpu
cooling_name:gpu     <- 走 scan_cooling_device()，绑定到真实 cpufreq/GPU cooling_device
def_target:0
select_higher:1
]
```

`temp_state` 用的是 `path:` 字段，不是 `cooling_name:` 字段——这是两种完全不同的绑定方式。

### 1.2 二进制侧确认：`generic_devices_init`（0xc1a0）+ `devices_init`（0xc7e4）

- `generic_devices_init`（0xc1a0）解析 `thermald-devices.conf`：遇到 `cooling_name` 字段调用 `scan_cooling_device()`（0xdb34，遍历 `/sys/class/thermal/cooling_device*/type` 找同名 cooling device，取其 `cur_state` 路径）；遇到 `path` 字段则直接拿 `path` 字段原样做 sysfs 路径，**不经过 cooling_device 查找**。`temp_state` 走的是后者。
- `devices_init`（0xc7e4）`LABEL_13` 块把 `generic_devices_init` 产出的每个条目统一 `open(path, O_RDWR)`，并把回调指针统一设成 `generic_set_level`（地址存在设备结构体 **偏移+72**，与任务描述里 `select_device_target` 通过 `*(device+72)` 做虚派发完全吻合，`select_device_target` @ 0xbe3c 已反编译确认）。
- `generic_set_level`（0xd458）反编译内容：把计算出的 target 整数格式化成 `"%d"` 字符串，`write()` 进该设备的 fd，然后 `lseek` 归零。**没有任何 cpufreq、cooling_device cur_state、或"降频"语义**——纯粹是把一个数字写进一个 sysfs 文件。对 `battery`/`wireless_charge` 这两个名字有特判（按屏幕状态做取整/取余），`temp_state` 没有任何特判分支。

### 1.3 对比：SS-CPU0/SS-CPU6（真正的 CPU 降频通道）绑定了什么

`devices_init` 另有一段专门构造 `cpu%d` 设备（这才是 `[*-SS-CPU0]`/`[*-SS-CPU6]` 实际驱动的对象）：
- 优先尝试 `open("/sys/class/thermal/thermal_message/cpu_limits", O_RDWR)`，成功则回调设为 `thermal_cpu_set_level`（0xdf00，写入格式 `"%s %d"`，即 `"cpu0 806400"` 这种带设备名前缀的字符串，写进**所有 CPU 共享的同一个** `cpu_limits` 节点，由内核/其他组件按设备名解析分发）。
- 若 `cpu_limits` 打开失败，退回 `open("/sys/devices/system/cpu/cpu%d/cpufreq/scaling_max_freq", O_RDWR)`，回调 `std_cpu_set_level`（0xddb0，直接写 `scaling_max_freq`）。

即：`cpu_limits` 和 `scaling_max_freq` **只服务于 `cpu%d` 这一类设备**（对应 SS-CPU0/SS-CPU6 的 35°C 起降频曲线），和 `temp_state` 的 `generic_set_level`/`path` 绑定是完全两套独立的设备结构体，互不相干。

`cpu_nolimit_temp` 也是另一套独立机制：字符串 xref 只出现在 `main()` 和专门的 `cpu_nolimit_temp_thread`（0x6dd0，用 `inotify` 监听该节点被写入后 `atoi` 读回存进 `dword_169B4`/`dword_169B8`），和 TEMP_STATE 的注册/派发路径没有交集。

### 1.4 结论对 owner 问题的回答

TEMP_STATE 绑定的是 (a) `/sys/class/thermal/thermal_message/temp_state`——纯状态输出节点，PowerKeeper 的 `ThermalManager` 只读它做"按位解码出 display 控制码"用（见 `PERF_BASELINE_DRAFT.md` 6.2.3节），这条链路本身不写任何 cpufreq/cooling_device。**不是** (b) 直接写 `cpu_limits`/`cpu_nolimit_temp` 或任何 cpufreq 节点的设备。`PERF_BASELINE_DRAFT.md` 0.1节"TEMP_STATE 不是硬件安全线、是刷新率节流的输入"的判断在二进制层面得到完整证实：这条 45/48/51/53°C 阶梯除了喂给 PowerKeeper 的刷新率锁定（6.2节已确认）之外，在 mi_thermald 自身的设备注册表里也没有任何路径指向 CPU/GPU 频率控制。

---

## 2. `miuibooster` 原生二进制：`framepredict_dynconfig.xml` 的 `<thermal>` 表到底是不是硬性限频

**结论（有确凿证据）：不是硬性 cpufreq 限频写入。`big`/`pri`/`glv` 只是"要不要批准一次 frame rescue 性能提升请求"的算法输入上限，真正的性能动作走 Qualcomm `libqti-perfd-client.so` 的 perf-lock/perf-hint IPC，不是直接写 `scaling_max_freq`。**

### 2.1 XML 解析链路

- `DynamicFrameRescueConfig::parseThermalConfig`（0x42428）解析 `<thermal>` 段。
- `DynamicFrameRescueConfig::parseScheduleInfoNew`（0x42658）解析每条 `<trig temp big pri glv>`，`freqbig`/`freqpri` 字符串 xref 都指向这个函数，存进 `ScheduleInfoNew` 结构体。

### 2.2 `big`/`pri` 唯一的消费点：`FrameRescueCenter::intelligentSchCPUNew`（0x39074）

反编译关键逻辑：
```
v12 = BoostCenter::scalingMaxFreq(..., "big核CPU编号") / 1000;   // 读当前 scaling_max_freq
v13 = BoostCenter::scalingMaxFreq(..., "pri核CPU编号") / 1000;
if (v12 <= v11 || v13 <= v10)   // v11/v10 = 来自XML的 freqbig/freqpri 限值（按危险等级索引）
    // 走 "fail scaling_max_freq_big=%d, scaling_max_freq_pri=%d, bigLimit=%d, priLimit=%d" 分支，不批准/记录失败
```
`BoostCenter::scalingMaxFreq`（0x35e34）反编译确认：`_open_2(path, 0)`——flag=0=**O_RDONLY**，纯读取当前 `scaling_max_freq` 值做比较，**全二进制范围内没有任何地方以写模式打开 `scaling_max_freq`**。即 XML 里的 `big`/`pri` 数值，是用来判断"当前实际频率是否已经被限制在这个温度档位该有的上限之下"——是一个**门槛判断用的参考值**，不是主动下发的限频命令。

### 2.3 真正的性能动作走哪：`libqti-perfd-client.so`

`BoostCenterQcom::perf_hint_hc`/`perfLockAcquire`（0x4632c / 0x46230）等方法都是通过对象 vtable（偏移 48/64）做虚派发，该对象来自动态加载的 **`libqti-perfd-client.so`**（字符串 @0xe5f5，是高通标准 perf-lock/perf-hint 客户端库）——即 miuibooster 请求 CPU/GPU 性能变化的唯一出口，是高通私有 IPC 协议向 perfd 守护进程"申请一次性能锁/性能提示"，这是典型的**升频(boost)请求**接口，不是"写死频率上限"的降频/限频接口。`BoostCenterQcom::initCpuFreqLevelValue`（0x46b90）里按 SoC id（246/292/293/...）查的是一张静态"等级→实际频率"映射表，用于把 `requestCpuHighFreq(uid, level, timeoutms)` 的 `level` 参数换算成具体频率传给 perf-lock IPC，和 XML 里的 `big`/`pri` 毫无关系。

### 2.4 结论

`framepredict_dynconfig.xml` 的 `<thermal>` 温度天花板表，在 miuibooster 原生二进制里确认是**算法输入参考值**（判断当前频率是否已经低于/高于该温度档位该有的水位，从而决定批准还是拒绝一次"frame rescue"升频申请），**不是直接执行 `cpufreq` 限频写入的硬限制**。真正的频率变更动作（无论升频还是任何限制）都委托给高通闭源的 `libqti-perfd-client.so`/perfd，本二进制里没有找到任何直接写 `/sys/devices/system/cpu/*/cpufreq/scaling_max_freq`（或其他 cpufreq 节点）的代码路径。

---

## 3. `MiuiBooster.jar`：Java 侧角色

**结论：MiuiBooster.jar 是纯 Binder IPC 客户端桩代码（framework API），本身不读写任何 sysfs/thermal 配置，只是把调用转发给系统服务 `miuiboosterservice`（由 native `miuibooster` 守护进程实现）。**

- `jadx_out_miuibooster/sources/com/miui/performance/` 下 10 个文件，核心类 `MiuiBooster.java`：构造函数里 `ServiceManager.getService("miuiboosterservice")` 拿到 Binder，`IMiuiBoosterManager.Stub.asInterface()` 转成 AIDL 接口代理。
- 提供的方法（`requestCpuHighFreq(uid, level, timeoutms)`、`requestGpuHighFreq`、`requestBindCore`、`requestThreadPriority`、`registerThermalEventCallback` 等，`Constants.java` 里常量名对应）全部是 `this.sMiuiBoosterService.xxx(...)` 的一层转发 + 日志 + 权限检查（`checkPermission`/`sPermissionGranted`），**方法体里没有任何 `File`/`sysfs`/native 调用**。
- `requestCpuHighFreq(uid, level, timeoutms)` 用的是 `level`（等级），与第2节native侧 `BoostCenterQcom::initCpuFreqLevelValue` 的"SoC等级→频率"映射表参数形态完全对应——印证这就是其他 App/系统组件（如 PowerKeeper、游戏SDK）申请性能提升的框架层入口，真正执行在 `miuiboosterservice`（native miuibooster 守护进程）一侧。
- `IThermalEventCallBack`/`IThermalEventBinderCallBack`：提供"注册回调，native 侧 thermal level 变化时通知 App"的机制，是**下行通知**接口，不是上行限频指令。

即：MiuiBooster.jar 与 `framepredict_dynconfig.xml` 没有直接关系（该 XML 只被 native miuibooster 读取），jar 是提供给其他 Java 组件使用的**纯转发层**，不构成清理目标本身（它只是一层 API，清理 native miuibooster 或删除其服务注册会让这层 API 自然变成空调用，不需要对 jar 单独做改动）。

---

## 附：关键地址/位置速查

| 发现 | 位置 |
|---|---|
| TEMP_STATE 设备路径绑定（path: 字段） | `thermal_out/conf/thermald-devices.conf:20-26` |
| 设备注册解析 | `bin_mi_thermald` `generic_devices_init` @ 0xc1a0 |
| 设备初始化+回调绑定 | `bin_mi_thermald` `devices_init` @ 0xc7e4 |
| 虚派发（`*(device+72)`） | `bin_mi_thermald` `select_device_target` @ 0xbe3c |
| temp_state 的写回调 | `bin_mi_thermald` `generic_set_level` @ 0xd458 |
| SS-CPU0/SS-CPU6 的写回调（真降频） | `bin_mi_thermald` `thermal_cpu_set_level` @ 0xdf00、`std_cpu_set_level` @ 0xddb0 |
| cpu_nolimit_temp 独立机制 | `bin_mi_thermald` `cpu_nolimit_temp_thread` @ 0x6dd0 |
| XML `<thermal>` 解析 | `miuibooster` `DynamicFrameRescueConfig::parseThermalConfig` @ 0x42428、`parseScheduleInfoNew` @ 0x42658 |
| big/pri 唯一消费点（门槛判断，非写限频） | `miuibooster` `FrameRescueCenter::intelligentSchCPUNew` @ 0x39074 |
| scaling_max_freq 只读比较 | `miuibooster` `BoostCenter::scalingMaxFreq` @ 0x35e34（`_open_2(path, 0)`=只读） |
| 真正性能动作出口 | `miuibooster` 动态加载 `libqti-perfd-client.so`（字符串 @0xe5f5），经 `BoostCenterQcom::perf_hint_hc`/`perfLockAcquire` 虚派发 |
| MiuiBooster.jar 转发层 | `jadx_out_miuibooster/sources/com/miui/performance/MiuiBooster.java`、`IMiuiBoosterManager.java` |
