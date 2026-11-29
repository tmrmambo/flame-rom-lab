import os, re, sys
base = r"C:\Users\mujica\flame-lab\jadx_src\com.xiaomi.bluetooth\sources"
def show(rel, a, b, width=185):
    p = os.path.join(base, rel.replace("/", "\\"))
    print(f"\n----- {rel} {a}-{b}")
    if not os.path.exists(p): print("   (missing)"); return
    for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
        if a <= i <= b:
            t = l.rstrip()
            print(f"{i:5d}: {t[:width]}{'...' if len(t) > width else ''}")
def grep(rel, pat, maxn=20, width=170):
    p = os.path.join(base, rel.replace("/", "\\"))
    print(f"\n== grep {pat!r} in {rel}")
    if not os.path.exists(p): print("   (missing)"); return
    n = 0
    for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
        if re.search(pat, l):
            n += 1
            if n <= maxn: print(f"{i:5d}: {l.strip()[:width]}")
for a in sys.argv[1:]:
    parts = a.split("|")
    if parts[0] == "show": show(parts[1], int(parts[2]), int(parts[3]))
    else: grep(parts[1], parts[2], int(parts[3]) if len(parts) > 3 else 20)
