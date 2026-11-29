import os, re, collections
base = r"C:\Users\mujica\flame-lab\jadx_src\com.xiaomi.bluetooth\sources"
def P(rel): return os.path.join(base, rel.replace("/", os.sep))
def show(rel, a, b, width=200):
    p = P(rel); print(f"\n----- {rel} {a}-{b}")
    if not os.path.exists(p): print("   (missing)"); return
    for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
        if a <= i <= b:
            t = l.rstrip(); print(f"{i:5d}: {t[:width]}{'...' if len(t) > width else ''}")
show("F1/v.java", 228, 262)
# which strings are passed as event names / keys at OneTrack call sites in the app's own code
rx_call = re.compile(r"OneTrackInterfaceUtil\.getInstance\(\)\.(\w+)\(([^;]{0,220})")
names = collections.Counter(); samples = {}
keys = collections.Counter()
for dp, dn, fn in os.walk(base):
    if re.search(r"\\(A1|K1|L1|Q0|F1|H1|com\\xiaomi\\onetrack|androidx|kotlin|okhttp3|com\\google|com\\amap)(\\|$)", dp[len(base):] + "\\"): continue
    for f in fn:
        if not f.endswith(".java"): continue
        p = os.path.join(dp, f)
        try: t = open(p, encoding="utf-8", errors="replace").read()
        except OSError: continue
        for m in rx_call.finditer(t):
            names[m.group(1)] += 1
            samples.setdefault(m.group(1), (p[len(base) + 1:], m.group(2)[:150]))
print("\n== OneTrackInterfaceUtil methods called by the app's own code:")
for n, c in names.most_common(25): print(f"  {c:4d}  {n}   e.g. {samples[n][0]}: {samples[n][1]}")
# the util class itself
for dp, dn, fn in os.walk(base):
    if "OneTrackInterfaceUtil.java" in fn:
        print("\nOneTrackInterfaceUtil at", os.path.join(dp, "OneTrackInterfaceUtil.java")[len(base) + 1:])
        show(os.path.join(dp, "OneTrackInterfaceUtil.java")[len(base) + 1:], 20, 120, 170)
        break
