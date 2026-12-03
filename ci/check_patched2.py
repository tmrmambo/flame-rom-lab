import os, zipfile, glob, re
R = r"C:\Users\mujica\flame-lab"
w = glob.glob(os.path.join(R, "tmp", "patch_*"))
print("work dirs:", w)
w = sorted(w, key=os.path.getmtime)[-1]
print("using", w, os.listdir(w), os.listdir(os.path.join(w, "dec"))[:20])
p = os.path.join(w, "dec", "smali_classes3", "com", "android", "settings", "cloud", "util", "Utils.smali")
s = open(p, encoding="utf-8").read().split("\n")
for i, l in enumerate(s):
    if l.startswith(".method") and "scheduleCloudControlJobs" in l: print("EDITED SMALL FILE:", "\n".join(s[i:i + 6])); break
# is the same class also in other smali dirs?
for d in sorted(os.listdir(os.path.join(w, "dec"))):
    q = os.path.join(w, "dec", d, "com", "android", "settings", "cloud", "util", "Utils.smali")
    if os.path.exists(q): print("class file present in", d)
for nm in ("rebuilt.apk", "aligned.apk", "unsigned.apk"):
    z = zipfile.ZipFile(os.path.join(w, nm)); names = [n for n in z.namelist() if n.endswith(".dex")]
    print(nm, [(n, z.getinfo(n).file_size) for n in names])
# search the raw dex bytes for a marker string of the original method body: log("scheduleCloudControlJobs") string is used in the method
for nm in ("rebuilt.apk", "out"):
    pth = os.path.join(w, "rebuilt.apk") if nm == "rebuilt.apk" else os.path.join(R, "out", "HTMLViewer_patched.apk")
    z = zipfile.ZipFile(pth)
    for n in z.namelist():
        if n.endswith(".dex"):
            d = z.read(n)
            print(nm, n, "has 'scheduleCloudControlJobs' string:", b"scheduleCloudControlJobs" in d, "| count:", d.count(b"scheduleCloudControlJobs"))
orig = zipfile.ZipFile(os.path.join(R, "apks_out", "apk", "system", "system", "priv-app", "HTMLViewer", "HTMLViewer.apk"))
d = orig.read("classes3.dex"); print("original classes3.dex: count of the string:", d.count(b"scheduleCloudControlJobs"))
