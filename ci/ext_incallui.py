import os, tarfile, re, collections
from compression import zstd
R = r"C:\Users\mujica\flame-lab"
D = os.path.join(R, "jadx_src")
J = os.path.join(R, "jadx_out7", "com.android.incallui.tar.zst")
n = 0
with zstd.open(J, "rb") as z, tarfile.open(fileobj=z, mode="r|") as t:
    for m in t:
        dest = os.path.join(D, *m.name.replace("\\", "/").split("/"))
        if m.isdir(): os.makedirs(dest, exist_ok=True); continue
        if not m.isfile(): continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as o: o.write(t.extractfile(m).read())
        n += 1
print("extracted", n)
base = os.path.join(D, "com.android.incallui", "sources")
rg = re.compile(r"call_?record|CallRecord|Recorder|recording", re.I)
files = collections.Counter()
for dp, dn, fn in os.walk(base):
    for f in fn:
        if not f.endswith(".java") or f == "R.java": continue
        p = os.path.join(dp, f)
        s = open(p, encoding="utf-8", errors="replace").read()
        k = len(rg.findall(s))
        if k: files[os.path.relpath(p, base)] = k
for p, k in files.most_common(14): print(k, p)
