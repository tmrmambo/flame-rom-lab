import sys, os, time, importlib.util, re
R = r"C:\Users\mujica\flame-lab"
sys.argv = ["x", R, os.path.join(R, "tmp")]
spec = importlib.util.spec_from_file_location("sw", os.path.join(R, "ci", "sweep_scan.py")); sw = importlib.util.module_from_spec(spec); spec.loader.exec_module(sw)
apk = os.path.join(R, "apks_out", "apk", "system", "system", "priv-app", "HTMLViewer", "HTMLViewer.apk")
sz = os.path.getsize(apk)
t = time.time(); p, res = sw.process(apk); dt = time.time() - t
print(f"process() on HTMLViewer.apk: {sz/1e6:.1f} MB zip, {dt:.1f} s, {len(res['hits'])} hits, members scanned {res['members']}")
# which sub-pattern is slow: time each against the biggest dex
import zipfile
z = zipfile.ZipFile(apk); name = max((i for i in z.infolist() if i.filename.endswith('.dex')), key=lambda i: i.file_size)
d = z.read(name); print("test blob", name.filename, len(d) / 1e6, "MB")
for cat, rx in sw.ENRX.items():
    t = time.time(); n = sum(1 for _ in rx.finditer(d)); print(f"  {cat:14s} {time.time()-t:6.2f} s  ({n} matches)")
t = time.time(); n = sum(1 for _ in sw.ZHRX.finditer(d)); print(f"  {'ZH words':14s} {time.time()-t:6.2f} s  ({n} matches)")
t = time.time(); n = sum(1 for _ in sw.BIGEN.finditer(d)); print(f"  {'BIGEN (all EN)':14s} {time.time()-t:6.2f} s  ({n} matches)")
