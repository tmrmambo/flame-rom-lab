import difflib, os
R = r"C:\Users\mujica\flame-lab"
base = open(os.path.join(R, "ci", "patch_apk.py"), encoding="utf-8").read().split("\n")
for name, p in (("P1", r"reports\P1\patch_apk_p1.py"), ("P2", r"ci\patch_apk_p2.py"), ("P3", r"reports\P3\patch_apk_p3.py")):
    new = open(os.path.join(R, p), encoding="utf-8").read().split("\n")
    d = list(difflib.unified_diff(base, new, "ci/patch_apk.py", p, lineterm="", n=1))
    print(f"\n################ {name}: {p}  ({len(d)} diff lines)")
    print("\n".join(d[:170]))
