import os, re
J = r"C:\Users\mujica\flame-lab\jadx_src\com.miui.securitycenter\sources"
def show(rel, a, b):
    p = os.path.join(J, *rel.split("/"))
    L = open(p, encoding="utf-8", errors="replace").read().split("\n")
    print(f"----- {rel} ({len(L)} lines) {a}-{b}")
    for i in range(a - 1, min(b, len(L))): print(f"{i+1}: {L[i].rstrip()[:230]}")
show("Z0/a.java", 40, 90)
show("com/miui/antispam/policy/b.java", 44, 110)
print("\n=== who uses report_sms / report_sms_pending / ReportedNumberPolicy / P0.a")
rg = re.compile(r"report_sms|ReportedNumberPolicy|P0\.a\b|Z0\.a\b|import Z0\.|cloudphonelist")
n = 0
for dp, dn, fn in os.walk(J):
    for f in fn:
        if not f.endswith(".java"): continue
        p = os.path.join(dp, f)
        try: L = open(p, encoding="utf-8", errors="replace").read().split("\n")
        except Exception: continue
        for i, l in enumerate(L):
            if rg.search(l) and "import" not in l[:7]:
                print(f"{os.path.relpath(p, J).replace(chr(92), '/')}:{i+1}: {l.strip()[:200]}"); n += 1
                if n > 30: raise SystemExit
