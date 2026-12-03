import os, tarfile, sys, re, collections, json
from compression import zstd
R = r"C:\Users\mujica\flame-lab"
D = os.path.join(R, "jadx_src")
src = sys.argv[1]
for label in sys.argv[2:]:
    J = os.path.join(R, src, label + ".tar.zst")
    n = 0
    with zstd.open(J, "rb") as z, tarfile.open(fileobj=z, mode="r|") as t:
        for m in t:
            dest = os.path.join(D, *m.name.replace("\\", "/").split("/"))
            if m.isdir(): os.makedirs(dest, exist_ok=True); continue
            if not m.isfile(): continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as o: o.write(t.extractfile(m).read())
            n += 1
    print(label, "extracted", n)
