import os, re, sys
R = r"C:\Users\mujica\flame-lab\btapex_out"
# the job only kept files that matched; find them
def find(name):
    for dp, dn, fn in os.walk(os.path.join(R, "matched")):
        if name in fn: yield os.path.join(dp, name)
def show(name, a, b, width=215):
    ps = list(find(name))
    print(f"\n----- {name} {a}-{b}  ({len(ps)} copy)")
    if not ps: print("   (not kept)"); return
    for i, l in enumerate(open(ps[0], encoding="utf-8", errors="replace"), 1):
        if a <= i <= b:
            t = l.rstrip(); print(f"{i:5d}: {t[:width]}{'...' if len(t) > width else ''}")
show("BluetoothManagerService.java", 1340, 1372)
show("BluetoothManagerService.java", 398, 414)
show("MiuiBluetoothRestrictStateManager.java", 245, 300)
