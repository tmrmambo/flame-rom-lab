import os, re, sys
R = r"C:\Users\mujica\flame-lab\jadx_src"
rx = re.compile(r"thermal_message/(sconfig|boost|temp_state|cpu_nolimit_temp)|\"sconfig\"|/sconfig\b|cpu_nolimit_temp|thermal_message")
labs = sys.argv[1:]
for lab in labs:
    base = os.path.join(R, lab, "sources")
    if not os.path.isdir(base): print("(no", lab, ")"); continue
    n = 0
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.endswith(".java"): continue
            p = os.path.join(dp, f)
            try:
                for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
                    if rx.search(l):
                        n += 1
                        if n <= 14: print(f"[{lab}] {p[len(base)+1:]}:{i}: {l.strip()[:170]}")
            except OSError: pass
    print(f"[{lab}] total {n}", flush=True)
