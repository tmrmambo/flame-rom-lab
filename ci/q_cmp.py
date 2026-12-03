import os, re
J = r"C:\Users\mujica\flame-lab\jadx_src"
def find(lab, name):
    for dp, dn, fn in os.walk(os.path.join(J, lab)):
        if name in fn: return os.path.join(dp, name)
def show(lab, name, a, b):
    p = find(lab, name)
    if not p: print("NOT FOUND", lab, name); return
    L = open(p, encoding="utf-8", errors="replace").read().split("\n")
    print(f"----- {lab}/{name} {a}-{b} (of {len(L)})")
    for i in range(a - 1, min(b, len(L))): print(f"{i+1}: {L[i].rstrip()[:210]}")
show("services", "Policy.java", 70, 100)
show("miui-services", "AppStateManager.java", 1738, 1760)
show("miui-services", "PreStartFeedbackImpl.java", 236, 256)
show("miui-services", "MiuiDfcService.java", 100, 120)
show("miui-framework", "ExtraPackageManager.java", 128, 190)
