import os, re
R = r"C:\Users\mujica\flame-lab"
for pid in ("P1", "P2", "P3", "P4"):
    t = open(os.path.join(R, "reports", pid, "report.md"), encoding="utf-8", errors="replace").read()
    print(f"\n################ {pid} report.md ({len(t)} chars)")
    i = t.find("|")
    # the first table (patch table) and the sections that follow by heading
    print(t[:6500])
