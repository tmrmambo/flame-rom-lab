import json, os, collections
R = r"C:\Users\mujica\flame-lab"
rows = json.load(open(os.path.join(R, "analysis", "vendor_hosts.json"), encoding="utf-8"))
for c in ("ADS", "TELEMETRY", "CLOUD-CTRL"):
    sel = sorted([r for r in rows if r[1] == c], key=lambda r: (-len(r[2]) - len(r[3]), r[0]))
    print(f"\n=== {c} ({len(sel)})")
    for h, _, pk, nat in sel:
        print(f"{len(pk):3d}apk {len(nat):2d}nat  {h}")
