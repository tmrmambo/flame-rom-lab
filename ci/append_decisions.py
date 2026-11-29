from datetime import date
p = r"C:\Users\mujica\flame-lab\analysis\DECISIONS.md"
t = open(p, encoding="utf-8").read()
marker = "## Update 2026-11-30"
if marker in t:
    print("already appended"); raise SystemExit
add = """

## Update 2026-11-30 (owner decisions, binding)

### Method order for anything that reports to Xiaomi
1. DELETE the package if safe. 2. Otherwise PATCH the reporting / cloud-fetch / keep-alive code out at the SOURCE, then re-sign with our own key
and add a <customized-permissions package=... sha256-cert-digest=.../> allow entry (system_ext + the package's own partition).
3. sysconfig component-override for named components. 4. hosts blocking only as a last-resort fallback (bypassable by proxy / DoH / built-in DNS).

### Per-package decisions
* com.xiaomi.bluetooth (Xiaomi Bluetooth extension): **DELETE.** Also delete overlay MiuiBtRRODeviceConfigOverlay and the 3 privapp entries
  (system/etc/permissions/privapp-permissions-miui-system.xml:49, system_ext/etc/permissions/privapp-permissions-miui-system-ext.xml:98,
  system_ext/etc/permissions/privapp_allowlist_com.xiaomi.bluetooth.xml). NO stub provider for now (see reports\\BT_REMOVAL.md: one unguarded call,
  ScanController.onAppleScanResultInternal, only reached by Apple-type advertisements; add a stub provider package only if a phone test crashes).
  Phone test: pair a normal headset, music, HFP call, OPP file send, tethering, toggle BT repeatedly, scan with an AirPods-type device nearby;
  logcat for "An exception was thrown by callback" / FATAL in com.android.bluetooth.
* Factory test tools (longcheertel AutoTest/cit, goodix gftest, fingerprints sensortesttool, silead factorytest, bsp.logmanager, egg, autoinstalls stub): **KEEP**
  (owner: generally harmless). Optional: component-override their boot / network parts.
* com.miui.securitycore, com.miui.securitycenter: **KEEP and make silent** (patch at source; specs in reports\\V6, V7). Do not break guardprovider / AdbInstallActivity.
* Qualcomm components: not touched. Google apps: not touched (GMS stays).
* Xiaomi cloud performance control: remove. Keep only a safety floor (mi_thermald + its encrypted thermal-*.conf, thermal HAL, kernel thermal, thermal brightness).
  Thermal files are NOT to be modified without a draft reviewed by the owner (AES-128-CBC, key=IV="thermalopenssl.h", see thermal_out\\plain and ci\\thermal_dec.py).

### Recommended by analysis, NOT yet confirmed by the owner (do not treat as binding)
* com.miui.calculator: DELETE (no other calculator in the image; owner to add a free offline one). com.android.printspooler: DELETE + remove feature android.software.print
  (vendor/etc/permissions/handheld_core_hardware.xml:52). com.xiaomi.account (+ cloud / finddevice / xmsf group): DELETE (reports\\U2, SA).
* Joyose: keep, patch out only the network code (reports\\V12). com.miui.home kept, globallauncher deleted with ro.miui.product.home fixed (reports\\U4).
* com.android.mms: DELETE-GUARDED (Google Messages is present); note it loses the fake-base-station (FAKECELL) message tag. com.android.contacts: cannot be deleted (only dialer), neutralise by component-override.

### Process
* Subagents: always model=balanced, at most 4-5 per batch, merge tasks where possible. Brief for subagents: analysis\\SUBAGENT_BRIEF.md (must use local_exec tools).
"""
open(p, "w", encoding="utf-8", newline="\n").write(t.rstrip() + add)
print("appended, new size", len(t + add))
