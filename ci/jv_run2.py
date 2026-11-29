import os, re
base = r"C:\Users\mujica\flame-lab\jadx_src\com.xiaomi.bluetooth\sources"
def P(rel): return os.path.join(base, rel.replace("/", os.sep))
def show(rel, a, b, width=330):
    p = P(rel); print(f"\n----- {rel} {a}-{b}")
    if not os.path.exists(p): print("   (missing)"); return
    for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
        if a <= i <= b:
            t = l.rstrip(); print(f"{i:5d}: {t[:width]}{'...' if len(t) > width else ''}")
def grep_all(rx, maxn=14, width=170, only=None):
    print(f"\n== grep /{rx}/ across the package (excluding bundled libs)")
    n = 0
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.endswith(".java"): continue
            p = os.path.join(dp, f); rel = p[len(base) + 1:]
            if only and not re.search(only, rel): continue
            try:
                for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
                    if re.search(rx, l):
                        n += 1
                        if n <= maxn: print(f"  {rel}:{i}: {l.strip()[:width]}")
            except OSError: pass
    print(f"  ({n} total)")
show("com/android/bluetooth/ble/app/headset/Z.java", 46, 50)
grep_all(r"SecurityDeviceSignManager|SecurityDeviceReporter|SecurityDeviceReport\b", 14)
grep_all(r"GuestAccountOnlineFetcher|GuestAccountManager|getGuestAccount|fetchGuest", 10)
