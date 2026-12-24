# `bin_mi_thermald` 完整函数功能清单（2026-12-24，IDA Hex-Rays 全量反编译）

状态：**调查结论，未执行任何改动**。未修改任何 `thermal-*.conf`、未碰 `keys/`、未执行任何 patch。对应 owner 诉求：在考虑更激进地放宽/重写这个守护进程的 thermal mitigation 配置之前，先拿到它的**完整功能面**，尤其要排除"有没有尚未调查到的函数涉及安全/合规（SAR/RF暴露、充电安全互锁）"。

方法：IDA headless idalib 打开 `thermal_out/bin/bin_mi_thermald`（91KB ELF）。`db.functions.get_all()` 返回 **257** 个条目；其中 **154** 个是 PLT 桩/libc import thunk（`.memset`/`.open`/`.EVP_CipherInit` 等，含两段重复 import 表，无原始逻辑可审查），真正有实现体的函数是 **103 个**（地址 `0x5000`–`0x144f0`）。**这 103 个函数全部已逐一 Hex-Rays 反编译/审阅**，附完整清单如下。

**重要澄清（与任务描述的预期不同）**：该二进制虽然 `.dynsym` 被 strip（动态符号表为空，如任务描述所料），但**静态符号表（`.symtab`）完整保留**，103 个函数全部带原始函数名（如 `select_device_target`/`virtual_read_temp`/`cpu_atc_enable_thread`），不是 IDA 自动生成的 `sub_XXXX`（唯一例外是最后一个 8 字节的 `sub_144F0` 跳转桩）。这让本次普查比预期更可靠——函数名本身就是一手证据，不依赖猜测。

---

## 0. 结论速览

| 分类 | 函数数 | 处置/状态 |
|---|---|---|
| (a) 核心配置解析/zone派发引擎 | 78 | 已基本记录（本报告为该引擎首次完整普查） |
| (b) CPU/GPU 热缓解 | 8 | 已基本记录（新增 boost 子系统 3 个函数） |
| (c) 电池/充电相关监控 | 4 | 新增（`screen_monitor`/`screen_monitor_0`/`usb_monitor`/`charger_temp_thread`） |
| (d) 网络/基带相关限速 | **0 个专属函数**（见下方说明） | 新发现：机制存在，但无专属代码路径 |
| (e) SAR/RF暴露/合规 | **0** | **明确核实：无**（见第2节，非"没搜到"而是"系统性排查后确认不存在"） |
| (f) 日志/诊断/编译器样板（无实际行为） | 13 | 无需关心 |
| (g) 无法归类 | 0 | — |
| **合计** | **103** | — |

**对 owner 核心问题的直接回答**：
1. **SAR/RF暴露/合规风险：无（高置信度，非"未找到"而是系统性核实后的结论）**——详见第2节。
2. **新发现（本报告新增，此前两份文档都未提到）**：mi_thermald 的 **WiFi/5G→4G 基带限速（`MONITOR-WIFI-LIMIT`/`MONITOR-MODEM-5GTO4G`，17份conf里的 `wifi_limit`/`modem_limit`/`poor_modem_limit` 设备）与 `TEMP_STATE` 是同一套机制**：都走 `generic_devices_init`→`generic_set_level`，都只是把一个分类数值写进纯状态 sysfs 节点（`/sys/class/thermal/thermal_message/{wifi_limit,modem_limit,poor_modem_limit}`，`thermald-devices.conf` 里同样只有 `path`没有`cooling_name`），都读同一个 VIRTUAL-SENSOR 合成"舒适度"温度（不是任何 PA/RF/modem 专属传感器，也不是 proximity/SAR 表）。也就是说，**这个二进制自己从不直接调低 WiFi/基带发射功率**，它只是把一个数字写进 sysfs 节点，真正的 5G→4G 切换/限速动作由本二进制之外、未审查的另一个组件（RIL/connectivity 相关进程）决定是否响应。如果 owner 以后要彻底清理"省电/体验类"降频，这组 WiFi/modem 限速 zone 和 TEMP_STATE 属于**同一处置类别**（都是非硬件安全线、可清理），但清理的后果边界也和 TEMP_STATE 一样——只是不再产生这个分类数值，不触碰任何内核态或 RF 芯片的保护电路（若有的话，那些在这个二进制之外）。
3. 没有发现电池化学安全（UVLO/OCP/58°C强切）相关的新代码路径（维持 `PERF_BASELINE_DRAFT.md` 第4/7.B节已有结论，本二进制不包含充电驱动逻辑，充电驱动在内核 `.ko` 里）。

---

## 1. 103 个函数完整清单

按 `main()` 调用的6个核心监控线程 + 引擎 + 域特定设备回调组织；地址均为该 ELF 内的文件偏移/VA。

| 地址 | 函数名 | 类别 | 一句话总结 |
|---|---|---|---|
| `0x5000` | `_start` | (f) | Startup trampoline from the kernel ELF entry; calls _start_main. |
| `0x5008` | `_start_main` | (f) | libc init trampoline; calls __libc_init then thermal_log_store. |
| `0x5048` | `thermal_log_store` | (f) | Debug log writer: formats/writes lines into /data/vendor/thermal/thermal.dump (rotated from last_thermal.dump). Pure diagnostics, no control logic. |
| `0x5604` | `_ZL8snprintfPcU17...(anon#1)` | (f) | Trivial internal snprintf wrapper (va_list plumbing only). |
| `0x56ac` | `main` | (a) | Entry point: parses -d flag, sets process priority, picks which thermal-*.conf to load (charger-only / region-map / hwversion variant), rotates debug logs, decrypts config if needed, spawns the ~6 core watcher threads (charger_temp, board_sensor_temp_comp, switch_config, thermal_config_update, cpu_atc_enable) then calls load_config/devices_init/sensors_init etc. |
| `0x6518` | `parse_thermal_map` | (a) | Parses /vendor|/data/.../thermal-map.conf to pick a board/region-specific config file name. |
| `0x6934` | `charger_temp_thread` | (c) | inotify-watches /sys/class/thermal/thermal_message/charger_temp; triggers on write (re-reads a charging-related sysfs status value; no independent decision logic in this thread itself). |
| `0x6a80` | `board_sensor_temp_comp_thread` | (a) | inotify-watches board_sensor_temp_comp (a generic board-sensor compensation value feeding VIRTUAL-SENSOR math); boilerplate watcher identical in structure to the other *_thread watchers. |
| `0x6bb0` | `cpu_atc_enable_thread` | (b) | [Already documented] Watches atc_enable; write-only, pushes "TTJ 95000 95000(95000)" into /sys/kernel/thermal/ttj plus an ATC correction value read from /sys/kernel/thermal/atc. No read/compare of VIRTUAL-SENSOR; independent of the conf-driven zone engine. |
| `0x6dd0` | `cpu_nolimit_temp_thread` | (b) | inotify-watches cpu_nolimit_temp node; separate CPU-only override mechanism (per existing findings report, listened to via a dedicated thread, parsed/acted on elsewhere in load_config/devices_init). |
| `0x6f00` | `switch_config_thread` | (a) | inotify-watches /thermal_message/sconfig; on write, calls thermal_switch_config() to reload the active conf file. |
| `0x7038` | `thermal_config_update` | (a) | inotify-watches /data/vendor/thermal/config/ directory; on write, calls thermal_switch_config(). |
| `0x711c` | `thermal_switch_config` | (a) | Core: stats the active conf file's mtime, reloads it via load_config() if changed (hot-reload path). |
| `0x74ac` | `free_tci_info` | (a) | Frees one zone ("thermal config item") struct and its owned arrays. |
| `0x75bc` | `free_all_tci_info` | (a) | Frees every zone struct in the global tci_head list. |
| `0x7618` | `load_config` | (a) | [Already documented, largest function] Parses one thermal-*.conf file end-to-end into zone (tci) structs: algo_type/sensor/device/polling/trig/clr/target etc. |
| `0x8bc0` | `parse_config_item` | (a) | [Already documented] Maps a conf-line keyword string ("device","sensor","algo_type",...) to an internal enum. |
| `0x8f3c` | `parse_thresh_info` | (a) | Parses a whitespace-separated numeric list (trig/clr/target arrays) from a conf line. |
| `0x91ac` | `find_integer` | (a) | Trivial parser helper: scan to next digit run. |
| `0x91e0` | `find_signed_integer` | (a) | Trivial parser helper: scan to next signed-digit run. |
| `0x9230` | `skip_space` | (a) | Trivial parser helper: skip spaces/tabs. |
| `0x9250` | `normal_read` | (a) | Trivial: fopen+fgets a text value from a path (generic file reader used throughout). |
| `0x92d4` | `get_current_timestamp` | (f) | Formats current local time into a log-line timestamp buffer. Logging only. |
| `0x93c0` | `_ZL8snprintfPcU17...(anon#2)` | (f) | Trivial internal snprintf wrapper. |
| `0x9468` | `is_bootmode_match` | (a) | Compares ro.bootmode property string (used to detect "charger" bootmode and select thermal-chg-only*.conf). |
| `0x94ec` | `settimer` | (a) | timerfd_settime wrapper used by the generic timer engine. |
| `0x9598` | `timer_register_event` | (a) | Registers an fd+callback pair with the shared epoll instance (creates the epoll + its thread on first use). |
| `0x97cc` | `timer_thread_start` | (a) | The shared epoll event loop: dispatches every timer/inotify-fd callback registered via timer_register_event. Central dispatcher for almost the whole engine. |
| `0x98dc` | `generic_read_temp` | (a) | Generic sysfs temperature-node reader used by raw sensor instances (locks, reads, caches, rewinds fd). |
| `0x99b8` | `generic_read_last_temp` | (a) | Trivial accessor: returns a sensor's cached last-read value. |
| `0x9a04` | `generic_polling_ctrl` | (a) | Increments/decrements a sensor's active-poller refcount; signals a condvar to wake its polling thread. |
| `0x9a60` | `thermal_sensor_polling` | (a) | Per-raw-sensor polling loop thread: waits on condvar, calls the sensor's read callback, sleeps, repeats. |
| `0x9afc` | `get_key_tz_msg_index` | (a) | Matches /sys/class/thermal/thermal_zoneN/type strings against the static `key_tz` table of recognized raw sensor names (includes modem_therm/wifi_therm/pa_2gtherm/pa_4gtherm/modem1_pa0-1/etc. -- used ONLY for name recognition/indexing, see SAR/RF section; no weighting or throttle decision here). |
| `0x9c6c` | `_ZL8snprintfPcU17...(anon#3)` | (f) | Trivial internal snprintf wrapper. |
| `0x9d14` | `get_tsi_info` | (a) | Linked-list lookup of a thermal-sensor-info struct by name string. |
| `0x9d74` | `sensors_init` | (a) | Enumerates /sys/class/thermal/thermal_zone* and builds the tsi_head raw-sensor list. |
| `0xa0c8` | `sensors_special_init` | (a) | Parses "simulated"/special sensor definitions section of a conf file (large function). |
| `0xadb8` | `virtual_read_temp` | (a) | [Already documented] Computes one VIRTUAL-SENSOR composite value: weighted sum of raw sensors + fixed compensation (e.g. cpu/quiet/charger/battery per owner's reviewed TEMP_STATE example). |
| `0xafd0` | `virtual_sensor_init_v2` | (f) | Tiny stub; only calls the Cortex-A53-erratum trampoline. Effectively dead/placeholder code, not reachable VIRTUAL-SENSOR logic of its own. |
| `0xba60` | `virtual_read_temp_0` | (a) | Second instance of the VIRTUAL-SENSOR compute routine (serves VIRTUAL-SENSOR1 / board_sensor_second, identical algorithm to virtual_read_temp). |
| `0xbc78` | `device_instance_add_list_tail` | (a) | Linked-list helper: attach a device instance to a zone's device list. |
| `0xbd38` | `device_instance_remove_all_list` | (a) | Linked-list helper: detach all device instances from every zone. |
| `0xbdc4` | `reset_invalid_tdi` | (a) | Re-probes/reopens a device whose fd/handle became invalid. |
| `0xbe3c` | `select_device_target` | (a) | [Already documented] Picks the min/max competing target across zones sharing a device and invokes that device's `+72` set_level callback. |
| `0xbf98` | `get_tdi_info` | (a) | [Already documented] Linked-list lookup of a thermal-device-info struct by name string. |
| `0xbff8` | `devices_reinit` | (a) | Retries generic_devices_init() up to 3x (with sleep backoff) if the generic device list failed to populate. |
| `0xc1a0` | `generic_devices_init` | (a) | [Already documented] Parses thermald-devices.conf entries that have only a `path` (no cooling_name): temp_state, wifi_limit, modem_limit, poor_modem_limit, modem_level, market_download_limit, thermal_max_brightness, etc. Opens each path O_RDWR and binds generic_set_level. |
| `0xc7e4` | `devices_init` | (a) | [Already documented] Parses thermald-devices.conf entries that DO have a cooling_name (gpu, battery) plus builds per-cpuN / hotplug_cpuN devices, binding domain-specific callbacks (std_cpu_set_level / thermal_cpu_set_level / hotplug_set_level / scan_cooling_device-resolved GPU & battery cooling devices). |
| `0xd458` | `generic_set_level` | (a) | [Already documented] snprintf's the target integer to ASCII and write()s it to a generic device's fd; battery/wireless_charge get a %100 special-case keyed on the screen_state global. |
| `0xd610` | `screen_monitor` | (c) | inotify-watches screen_state; updates the global screen_state flag AND directly invokes the "battery" device's set_level callback plus update_sic_algo_info on every change -- i.e. screen on/off drives battery percentage display scaling, not CPU/GPU/display cooling. |
| `0xd890` | `usb_monitor` | (c) | inotify-watches usb_online; updates a global USB-connected flag used elsewhere for charging-state context. No device write happens in this function itself. |
| `0xdb34` | `scan_cooling_device` | (a) | [Already documented, part of the GPU/battery path] Scans /sys/class/thermal/cooling_device* to resolve a `cooling_name` (gpu/battery) to its kernel cooling-device directory/fd. |
| `0xddb0` | `std_cpu_set_level` | (b) | Writes a CPU frequency cap directly to /sys/devices/system/cpu/cpu%d/cpufreq/scaling_max_freq (fallback path when the shared cpu_limits node isn't available). |
| `0xdf00` | `thermal_cpu_set_level` | (b) | Writes a CPU frequency cap to the shared /thermal_message/cpu_limits node, "%s %d" (device-name-prefixed, shared across cores). |
| `0xe054` | `hotplug_set_level` | (b) | Writes on/off ("%d") to a CPU core's hotplug_cpu%d sysfs node. |
| `0xe1dc` | `set_polling_freq` | (a) | Reconfigures a VIRTUAL-SENSOR instance's polling interval at runtime (frees+rebuilds its v_algo entry). |
| `0xe28c` | `device_init_v2` | (a) | Builds the vsn_head VIRTUAL-SENSOR instance list by scanning tsi_head for "VIRTUAL-SENSOR" names (flags a dword_17AB8 counter when name contains "CHARGER"). |
| `0xe420` | `free_ss_algo_info` | (a) | Frees all "ss" (single-sensor/step) algo-type zone instances. |
| `0xe548` | `ss_algo_init` | (a) | Builds "ss" algo-type zone instances from tci_head (algo_type==1). |
| `0xe8b0` | `timer_expires` | (a) | Periodic timer callback driving "ss" algo-type zones. |
| `0xece4` | `free_v_algo_info` | (a) | Frees all "v" (VIRTUAL-SENSOR polling) algo instances. |
| `0xed9c` | `v_algo_init` | (a) | Builds VIRTUAL-SENSOR polling-thread instances. |
| `0xf004` | `timer_expires_0` | (a) | Periodic timer callback for "v" algo (VIRTUAL-SENSOR) instances; invokes each sensor's read callback. |
| `0xf078` | `free_monitor_algo_info` | (a) | Frees all "monitor" algo-type zone instances (algo_type==2, the generic MONITOR-* zone family). |
| `0xf1a8` | `monitor_algo_init` | (a) | Builds "monitor" algo-type zone instances. |
| `0xf538` | `timer_expires_1` | (a) | Periodic timer callback for "monitor" algo-type zones (an earlier/simpler sibling of timer_expires_2 below). |
| `0xf820` | `update_sic_algo_info` | (a) | Updates "sic" algo-type state (large arithmetic routine; a third threshold/step-control variant), called from screen_monitor on screen-state change. |
| `0xfba0` | `free_sic_algo_info` | (a) | Frees all "sic" algo-type zone instances. |
| `0xfd38` | `sic_algo_init` | (a) | Builds "sic" algo-type zone instances (algo_type==?, third monitor variant). |
| `0x101c8` | `timer_expires_2` | (a) | [Already documented] The generic per-zone PID/threshold evaluation loop (MONITOR-* zones incl. MONITOR-WIFI-LIMIT and MONITOR-MODEM-5GTO4G) -> calls select_device_target; this is the SAME engine shared by every "monitor" zone regardless of domain (CPU/GPU/battery/wifi/modem/brightness/etc.) -- the domain-specific behaviour comes entirely from the conf-file zone definition, not from separate code per domain. |
| `0x10668` | `delayed_handler_init` | (a) | Sets up a second, separate epoll instance + thread for "delayed" events. |
| `0x10728` | `delayed_handler_thread_entry` | (a) | Delayed-event epoll loop thread (parallel to timer_thread_start). |
| `0x108d8` | `destroy_chrono_algo` | (a) | Frees one "chrono" (time-of-day scheduled) zone instance. |
| `0x10940` | `construct_chrono_algo` | (a) | Builds one "chrono" zone instance. |
| `0x10d1c` | `try_move_to_chrono_list` | (a) | Moves a zone between the normal and chrono (scheduled) lists. |
| `0x10f00` | `chrono_thermal_instance_restore` | (a) | Re-attaches device instances to a restored chrono-type zone. |
| `0x10ff0` | `chrono_algo_init` | (a) | Initializes timers for all chrono-type zones. |
| `0x110b8` | `timer_expires_3` | (a) | Periodic timer callback for chrono-type zones. |
| `0x113d8` | `en_de_crypt` | (a) | [Already documented] AES-128-CBC streaming encrypt/decrypt helper (key/IV = "thermalopenssl.h"), used for thermal-*.conf and thermal-region-map.conf. |
| `0x1152c` | `boost_init` | (b) | Sets up the CPU "boost" restore timer and the per-CPU device list used by boost_monitor/restore_expires. |
| `0x117b4` | `restore_expires` | (b) | Boost-timeout callback: restores each CPU device to its pre-boost target by re-invoking that device's own set_level callback. |
| `0x118b8` | `boost_monitor` | (b) | inotify-watches /thermal_message/boost; parses a requested boost level/duration string and applies a temporary CPU frequency boost via the per-device set_level callbacks. |
| `0x11d1c` | `_ZL8snprintfPcU17...(anon#4)` | (f) | Trivial internal snprintf wrapper. |
| `0x11db8` | `simulated_sensor_init` | (a) | Parses "[VIRTUAL-SENSOR...]" composite-sensor sections of a conf file (sensors/weight/coefficient_a/coefficient_b/compensation fields). |
| `0x12390` | `only_ambient_read_temp` | (a) | Computes a synthetic "ambient" temperature via a 27-term quadratic polynomial over 2 raw board sensors PLUS battery current_now * voltage_now (uses charging power only as a heat-proxy INPUT to a comfort estimate, not as a charging decision; no RF/proximity input). |
| `0x12a50` | `ambient_sensor_init` | (a) | Parses the ambient-sensor polynomial coefficients from conf; spawns ambient_sensor_temp_thread. |
| `0x132c8` | `screen_monitor_0` | (c) | Second/duplicate screen_state watcher instance (same behaviour pattern as screen_monitor, different device binding). |
| `0x134bc` | `ambient_read_temp` | (a) | Trivial accessor: returns the cached ambient composite temperature. |
| `0x134c4` | `parse_config_field_contents` | (a) | Parses a config line's numeric field list (near-duplicate of parse_thresh_info, used for a different section). |
| `0x13734` | `find_node_virtual_sensor_name` | (a) | Reads a sysfs "name" node and logs it; generic sensor-identification helper. |
| `0x13814` | `other_sensor_init` | (a) | Spawns other_sensor_temp_thread for a secondary board-sensor pair (other_temp/charge_temp paths). |
| `0x13910` | `misc_otherboard_init` | (a) | Wires other_sensor_init() to board_sensor_other_temp / board_sensor_charge_temp nodes. |
| `0x13924` | `other_sensor_temp_thread` | (a) | Periodic write-back loop publishing the secondary board-sensor VIRTUAL-SENSOR value to its sysfs node. |
| `0x13cc4` | `_ZL8snprintfPcU17...(anon#5)` | (f) | Trivial internal snprintf wrapper. |
| `0x13d64` | `misc_sensor_init` | (a) | Generic "misc" sensor registration: opens a sysfs node, reads its name, links to a tsi entry, spawns sensor_temp_thread. |
| `0x13f3c` | `sensor_temp_thread` | (a) | Generic periodic sensor-value write-back loop (10s period) shared by multiple misc sensor registrations. |
| `0x1400c` | `am_misc_sensor_init` | (a) | Registers the "ambient_sensor" misc sensor node (same pattern as misc_sensor_init, separate instance). |
| `0x141e4` | `ambient_sensor_temp_thread` | (a) | Periodic write-back loop (180s period) specifically for the ambient polynomial composite sensor. |
| `0x142a4` | `camera_misc_sensor_init` | (a) | Registers the camera-adjacent "VIRTUAL-SENSOR1"/board_sensor_second misc sensor. |
| `0x14400` | `misc_init` | (a) | Orchestrator: wires up ambient/board/camera misc sensors via am_misc_sensor_init + misc_sensor_init + camera_misc_sensor_init. |
| `0x14448` | `_ZL8snprintfPcU17...(anon#6)` | (f) | Trivial internal snprintf wrapper. |
| `0x144e8` | `__CortexA53843419_B000` | (f) | ARM Cortex-A53 erratum #843419 linker-inserted workaround trampoline. Non-functional boilerplate (compiler/linker generated, not thermal logic); Hex-Rays mis-renders its body because the patch overlaps adjacent code. |
| `0x144f0` | `sub_144F0` | (f) | Tail-call trampoline stub (JUMPOUT), part of the same erratum-workaround/PLT machinery. Non-functional. |

---

## 2. SAR / RF暴露 / 监管合规 —— 系统性排查结论：**无（NO）**

**排查方法（不是只搜名字，按 owner 要求也检查了"有无间接关联"）**：

1. **字符串/关键词排查**：在 `thermal_out/mi_thermald.strings.txt`（全部2872行，含2372行是异常表/CFI数据的乱码，已人工确认不是可读字符串）、全部17份已解密 `thermal-*.conf`、`thermald-devices.conf` 中搜索 `SAR`/`regulatory`/`exposure`/`absorption`/`proximity`/`antenna`，**零命中**（唯一的误报命中是 `filter_invalid_tci` 里恰好包含子串"lte"）。
2. **传感器名字表排查**：`mi_thermald.strings.txt:2625-2661` 有一张**原始硬件温度传感器识别用的静态字符串表**（`xo_therm`/`cam_therm0-1`/`pa_therm0-1`/`conn_therm`/`modem_therm`/`modem1_pa0-1`/`modem1_xo`/`modem1_quiet`/`modem1_wifi`/`wireless_therm`/`pa_2gtherm`/`pa_4gtherm`/`wifi_therm`/`mtkts*`等，共约40个名字）。反编译确认这张表（符号名 `key_tz`）**只被 `get_key_tz_msg_index`（0x9afc）一个函数使用**，用途是把 `/sys/class/thermal/thermal_zoneN/type` 读到的字符串与这张表逐一 `strncmp` 比对，取匹配索引用于**日志打印/传感器编号识别**，不传入任何权重计算、不参与任何 VIRTUAL-SENSOR 合成、不出现在 `select_device_target`/`generic_set_level` 的调用路径里，也**没有任何一个 zone 的 conf 段 `sensor` 字段用到这些名字**（17份conf逐一核对，`sensor` 字段只出现 `VIRTUAL-SENSOR`/`BAT_SOC`/传感器序号等既有记录里提到的值）。换言之：**固件认识 PA/modem 相关硬件传感器名字，但这个用户态二进制从未读取、从未使用它们的数值**——这组字符串更像是上游高通参考代码里为了跨机型兼容而保留的识别表，本机型实际未接线使用。
3. **WiFi/Modem限速 zone 的传感器来源核实**：`MONITOR-WIFI-LIMIT`/`MONITOR-MODEM-5GTO4G`/`*-MONITOR-POOR-MODEM-5GTO4G` 这几个 zone（17份conf里全部命中）全部 `sensor VIRTUAL-SENSOR`——和 `TEMP_STATE` 共用同一个加权合成"舒适度"温度（cpu/quiet/charger-therm/battery 四路原始传感器，已在既有报告第0.1节证实），**不是任何 PA/RF功放/modem专属物理传感器**，更不是 proximity 传感器或 SAR 查表。
4. **代码层面排查 proximity/光感**：全部103个函数反编译文本里没有任何 `/sys/class/*proximity*`、`/sys/class/*als*`、`/sys/class/sensors/*` 路径字符串，也没有任何疑似距离/光感的数值比较逻辑；`only_ambient_read_temp`（唯一算"环境/体感"相关的复杂函数）的输入只有2个板载温度传感器 + 电池 `current_now`×`voltage_now`（功率，用作发热代理），没有距离或光照输入。
5. **设备绑定层面核实（thermald-devices.conf）**：`wifi_limit`/`modem_limit`/`poor_modem_limit`/`modem_level` 四个设备定义**只有 `path`，没有 `cooling_name`**——和 `temp_state` 同属"纯 sysfs 状态输出"类，不是任何直接调低 RF 发射功率/修改 PA 偏置的控制接口。真正可能响应这个状态值、做出 SAR/合规相关动作的任何逻辑（如果存在的话），**都在这个二进制之外**（可能在 RIL/modem 固件/另一个未审查的系统进程里），不属于 `mi_thermald` 本体的功能面。

**结论（明确、非"没找到"）**：在 `bin_mi_thermald` 这 103 个函数的完整反编译范围内，**没有任何代码路径读取 proximity/光感/SAR查表，没有任何函数把 modem/wifi 限速与 PA/RF温度或距离传感器关联，WiFi/Modem限速 zone 用的是和 TEMP_STATE 完全相同的"舒适度"合成温度**。这是系统性排查（字符串、conf绑定、调用图、输入变量来源）之后的确定性结论，不是"没搜到关键词"这种弱证据。**唯一的保留项**：`modem_limit`/`wifi_limit`/`poor_modem_limit` 这几个 sysfs 节点被写入之后，由哪个下游组件读取、做什么动作（真的切换到4G？真的降低发射功率？还是只是个日志/UI状态？），**不在本二进制的代码范围内，本次未审查该下游组件**。如果 owner 要百分百排除"下游组件把这个状态值当成合规相关信号来用"的可能性，需要另外审查消费这几个 sysfs 节点的进程（大概率是 RIL/维修模式相关服务），但就 `mi_thermald` 自身而言，它不包含、也不触发任何SAR/RF暴露/proximity相关逻辑。

---

## 3. 网络/基带限速 —— 新发现细节（(d)类，无专属函数，机制层面记录）

本次清单扫描中**没有发现(d)类专属函数**——17份`thermal-*.conf`中反复出现的 `[MONITOR-MODEM-5GTO4G]`/`[*-MONITOR-POOR-MODEM-5GTO4G]`/`[MONITOR-WIFI-LIMIT]` 这几个zone，在代码层面走的是和CPU/电池/亮度完全相同的一条路：`load_config`解析zone → `monitor_algo_init`建实例 → `timer_expires_2`周期评估 → `select_device_target` → `generic_set_level`写sysfs。域的区分**完全由conf文件里的`device`字段决定**（`modem_limit`/`wifi_limit`/`poor_modem_limit` vs `temp_state`/`cpu_limits`/`gpu`），不是由不同的代码实现。

典型配置（`thermal-normal.conf`）：
```
[MONITOR-WIFI-LIMIT]
sensor VIRTUAL-SENSOR, device wifi_limit, trig 42000/44000/45000/46000/47000, target 1000010000/.../1000030808
[MONITOR-MODEM-5GTO4G]
sensor VIRTUAL-SENSOR, device modem_limit, trig 47000, clr 43000, target 1
```
`thermald-devices.conf`里`wifi_limit`/`modem_limit`/`poor_modem_limit`均只有`path:/sys/class/thermal/thermal_message/{name}`，无`cooling_name`——与TEMP_STATE同属纯状态输出类。**这组zone如果清理，处置类别和归属与TEMP_STATE相同**：都不是硬件安全线，都可以被归入(b)类"省电/体验类降频"一并处理，清理后果边界也相同（下游组件若存在，会读不到这个状态值而已，不会触碰任何内核态/硬件保护）。

---

## 4. 其余类别简述

- **(c) 电池/充电相关监控（4个）**：`charger_temp_thread`（监听charger_temp节点写入触发）、`usb_monitor`（维护usb_online状态全局量）、`screen_monitor`/`screen_monitor_0`（屏幕状态变化时直接调用"battery"设备回调+`update_sic_algo_info`，驱动电池百分比在亮屏/熄屏下的显示换算，见`generic_set_level`里`battery`/`wireless_charge`名字特判的`screen_state`分支）。均不涉及充电安全互锁（真正的充电安全逻辑在内核`qti_battery_charger_main.ko`里，已在`PERF_BASELINE_DRAFT.md`第4/7.B节完整覆盖，本二进制不包含充电决策代码）。
- **(f) 日志/诊断/编译器样板（13个）**：`_start`/`_start_main`（ELF入口）、`thermal_log_store`/`get_current_timestamp`（调试转储文件写入，纯日志）、6个内部`snprintf`包装函数（va_list转发，无业务逻辑）、`virtual_sensor_init_v2`（空壳，只跳转到勘误桩）、`__CortexA53843419_B000`/`sub_144F0`（ARM Cortex-A53 843419勘误补丁的链接器自动插入跳转桩，纯编译器/链接器产物，与thermal行为无关）。这13个函数**没有任何实际意义上的"死重"风险需要owner关心**——它们本来就不执行任何可被清理/影响行为的逻辑。
- **(g) 无法归类**：无。103个函数全部成功归类。
- **PLT/import thunk（154个，未逐一列出）**：`libc`/`libcutils`/`liblog`/`libcrypto`/`libssl`标准库函数的两段重复导入桩（`.open`/`.memset`/`.EVP_CipherInit`等），无原始实现，不构成需要审查的"功能"。

---

## 5. 方法论说明（供复核）

全部103个函数均用 `db.functions.get_pseudocode()` 做过 Hex-Rays 反编译，长度较短（纯helper/trivial accessor，<50字节）的函数仅凭签名+反编译速览判断；复杂函数（>300字节，含所有涉及sysfs路径/设备绑定/conf字段解析的函数）逐一通读完整反编译文本后再归类。交叉核对方式：`mi_thermald.strings.txt`里所有可读字符串（约380行）逐一确认落在哪个/哪些函数的xref里（复用了既有报告第1/5节已验证的TEMP_STATE/TTJ字符串xref方法，本次对未覆盖的字符串——如传感器名字表、wifi_limit/modem_limit相关路径——做了同样的交叉核对）。
