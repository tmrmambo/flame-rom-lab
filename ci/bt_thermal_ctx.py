import os, re
R = r"C:\Users\mujica\flame-lab"
t = open(os.path.join(R, "reports", "W1", "report.md"), encoding="utf-8").read().splitlines()
print("== W1 report: full text of the lines that were truncated in my earlier view")
for i, l in enumerate(t):
    if l.startswith("### A4") or "mi_connect_service: binds" in l or l.startswith("* Telemetry: real SDKs") or l.startswith("* Hosts (owner class"):
        print(f"[{i+1}] {l}\n")
# A4 body is the next line after the header
for i, l in enumerate(t):
    if l.startswith("### A4"):
        print("A4 BODY:", t[i + 1], "\n")
print("== who switches the thermal scene (sconfig / thermal_message / temp_state) in Java")
rx = re.compile(r"thermal_message|/sconfig|sconfig|temp_state|thermal-(normal|nolimits|cgame|mgame|tgame)|THERMAL_SCENE|thermal_scene|ThermalScene", re.I)
for lab in ("com.miui.powerkeeper", "com.xiaomi.joyose", "com.miui.daemon", "com.miui.securitycenter"):
    base = os.path.join(R, "jadx_src", lab, "sources"); n = 0
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.endswith(".java"): continue
            p = os.path.join(dp, f)
            try:
                for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
                    if rx.search(l):
                        n += 1
                        if n <= 9: print(f"  [{lab}] {p[len(base)+1:]}:{i}: {l.strip()[:165]}")
            except OSError: pass
    print(f"  [{lab}] total {n}")
