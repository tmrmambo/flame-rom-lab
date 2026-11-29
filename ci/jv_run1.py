import os, re
base = r"C:\Users\mujica\flame-lab\jadx_src\com.xiaomi.bluetooth\sources"
def P(rel): return os.path.join(base, rel.replace("/", os.sep))
def show(rel, a, b, width=190):
    p = P(rel); print(f"\n----- {rel} {a}-{b}")
    if not os.path.exists(p): print("   (missing)"); return
    for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
        if a <= i <= b:
            t = l.rstrip(); print(f"{i:5d}: {t[:width]}{'...' if len(t) > width else ''}")
def grep(rel, rx, maxn=30, width=175):
    p = P(rel); print(f"\n== grep /{rx}/ in {rel}")
    if not os.path.exists(p): print("   (missing)"); return
    n = 0
    for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
        if re.search(rx, l):
            n += 1
            if n <= maxn: print(f"{i:5d}: {l.strip()[:width]}")
    print(f"   ({n} matching lines)")
Z = "com/android/bluetooth/ble/app/headset/Z.java"
grep(Z, r"https?://|\.put\(|addHeader|setRequestProperty|getString\(|Build\.|SystemProperties|Settings\.|getSerial|getMac|getAddress|getModel|region|locale|Locale")
show("com/xiaomi/passport/SecurityDeviceReporter.java", 25, 100)
