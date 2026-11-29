import os, re
R = r"C:\Users\mujica\flame-lab"
rx = re.compile(r"fakecell|FAKECELL|fake_cell|pseudo|JUDEG|sysbase|sms_id|baseStation|base_station|pseudoBase|NOTIFY_JUDEG", re.I)
def scan(lab, maxhits=30):
    base = os.path.join(R, "jadx_src", lab, "sources"); n = 0
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.endswith(".java"): continue
            p = os.path.join(dp, f)
            try:
                for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
                    if rx.search(l):
                        n += 1
                        if n <= maxhits: print(f"  [{lab}] {p[len(base)+1:]}:{i}: {l.strip()[:175]}")
            except OSError: pass
    print(f"  [{lab}] total: {n}")
print("== Joyose")
scan("com.xiaomi.joyose")
print("== phone")
scan("com.android.phone", 12)
print("== miui-services / miui-framework / services")
for lab in ("miui-services", "miui-framework", "services"): scan(lab, 12)
print("== other apps (any label) mentioning FAKECELL")
J = os.path.join(R, "jadx_src")
for lab in sorted(os.listdir(J)):
    if lab in ("com.xiaomi.joyose", "com.android.phone", "miui-services", "miui-framework", "services"): continue
    base = os.path.join(J, lab, "sources"); c = 0
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.endswith(".java"): continue
            try:
                t = open(os.path.join(dp, f), encoding="utf-8", errors="replace").read()
            except OSError: continue
            if re.search(r"FAKECELL|NOTIFY_JUDEG", t, re.I):
                c += 1
                if c <= 3: print(f"  [{lab}] {os.path.join(dp, f)[len(base)+1:]}")
