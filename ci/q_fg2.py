import os, re
R = r"C:\Users\mujica\flame-lab"
t = open(os.path.join(R, "reports", "Y1", "report.md"), encoding="utf-8", errors="replace").read()
for p in [r"(?i)net(work)? ?monitor", r"(?i)NetworkMonitor|NetMonitor|ConnectivityManager|registerNetworkCallback|CONNECTIVITY_CHANGE", r"(?i)what it (sends|uploads)|upload", r"(?i)ad request|LockScreenAdManager|Glance", r"(?i)consent|AGREE"]:
    ms = list(re.finditer(p, t))
    print(f"##### {p}: {len(ms)} hits")
    for m in ms[:3]:
        s = max(0, m.start() - 200); print("  ..." + re.sub(r"\s+", " ", t[s:s + 800]) + "\n")
