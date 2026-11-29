import os, re
R = r"C:\Users\mujica\flame-lab\btapex_out"
def find(name):
    for dp, dn, fn in os.walk(os.path.join(R, "matched")):
        if name in fn: return os.path.join(dp, name)
def ctx(name, line, before=8, after=14, width=205):
    p = find(name); print(f"\n----- {name} around {line}")
    if not p: print("   (not kept)"); return
    L = open(p, encoding="utf-8", errors="replace").read().splitlines()
    for j in range(max(0, line - 1 - before), min(len(L), line + after)):
        t = L[j].rstrip(); print(f"{j+1:5d}: {t[:width]}{'...' if len(t) > width else ''}")
ctx("ScanController.java", 785, 6, 16)
ctx("HyperAdapterService.java", 189, 8, 16)
ctx("RemoteDeviceType.java", 573, 6, 22)
ctx("RemoteDeviceType.java", 656, 6, 22)
ctx("Utils.java", 1088, 3, 4, 330)
ctx("ScanManager.java", 3107, 6, 8)
ctx("LeAudioStateMachine.java", 489, 6, 8)
