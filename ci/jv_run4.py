import os, re, collections
base = r"C:\Users\mujica\flame-lab\jadx_src\com.xiaomi.bluetooth\sources"
def show(rel, a, b, width=215):
    p = os.path.join(base, rel.replace("/", os.sep)); print(f"\n----- {rel} {a}-{b}")
    if not os.path.exists(p): print("   (missing)"); return
    for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
        if a <= i <= b:
            t = l.rstrip(); print(f"{i:5d}: {t[:width]}{'...' if len(t) > width else ''}")
show("p071t0/b.java", 1, 400, 215) if False else None
# payload of the device-info events
rx = re.compile(r"trackA2dpDeviceInfo|trackHfpDeviceInfo|trackBluetoothFastConnectInternal|trackMiHomeConnectInternal|trackMippStylusInfo")
for dp, dn, fn in os.walk(base):
    for f in fn:
        if not f.endswith(".java"): continue
        p = os.path.join(dp, f); rel = p[len(base) + 1:]
        if re.search(r"\\(androidx|kotlin|okhttp3|com\\google)\\", p): continue
        try: lines = open(p, encoding="utf-8", errors="replace").read().splitlines()
        except OSError: continue
        for i, l in enumerate(lines, 1):
            if rx.search(l) and "public" not in l and rel != r"com\android\bluetooth\ble\OneTrackInterfaceUtil.java":
                print(f"\n>>> {rel}:{i}")
                for j in range(max(0, i - 14), min(len(lines), i + 2)): print(f"  {j+1:5d}: {lines[j].strip()[:200]}")
                break
# identifiers read inside the two telemetry SDKs
print("\n\n== identifier reads inside telemetry SDK folders")
rxi = re.compile(r"getImei|getDeviceId|getMeid|getSubscriberId|Build\.getSerial|ANDROID_ID|getMacAddress|OAID|getOaid|GAID|AdvertisingId|getIccid|ro\.serialno|getAndroidId|getInstanceId|android_id|\"mcc\"|\"mnc\"|getNetworkOperator|getSimOperator|\"region\"|\"imei|\"oaid|\"gaid|\"aaid|\"android_id|\"mac")
for sub in ("A1", "K1", "L1", "Q0", "F1", "H1", r"com\xiaomi\onetrack"):
    d = os.path.join(base, sub); n = 0; ex = []
    for dp, dn, fn in os.walk(d):
        for f in fn:
            if not f.endswith(".java"): continue
            p = os.path.join(dp, f)
            try:
                for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
                    if rxi.search(l):
                        n += 1
                        if len(ex) < 6: ex.append(f"{p[len(base)+1:]}:{i}: {l.strip()[:150]}")
            except OSError: pass
    print(f"[{sub}] {n} hits"); [print("    ", e) for e in ex]
