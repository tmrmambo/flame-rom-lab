import os, re
R = r"C:\Users\mujica\flame-lab\bundle\tree\mi_ext\product\etc\cust_features"
print("regions with the unsupport flag vs without:")
yes, no = [], []
for d in sorted(os.listdir(R)):
    f = os.path.join(R, d, "cust_features.xml")
    if os.path.isfile(f):
        t = open(f, encoding="utf-8", errors="replace").read()
        (yes if "unsupport_call_recording_gl" in t else no).append(d)
print(" flag set (call recording unsupported):", yes)
print(" no flag:", no)
for d in ("in", "id", "ru", "tr", "global", "mx", "sg", "my", "ph", "gb", "uk", "cn", "default"):
    f = os.path.join(R, d, "cust_features.xml")
    if os.path.isfile(f):
        t = open(f, encoding="utf-8", errors="replace").read()
        print("\n", d, "->", re.sub(r"\s+", " ", t)[:420])
