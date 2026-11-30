import os, tarfile, sys, collections
from compression import zstd
R = r"C:\Users\mujica\flame-lab"
J = os.path.join(R, "jadx_out4", "com.android.thememanager.tar.zst")
D = os.path.join(R, "jadx_src")
tot = 0; inpkg = 0; bad = []; names = collections.Counter()
with zstd.open(J, "rb") as z, tarfile.open(fileobj=z, mode="r|") as t:
    for m in t:
        tot += 1
        if "/com/android/thememanager/" in m.name or m.name.startswith("com.android.thememanager/sources/com/android/thememanager"):
            inpkg += 1
        if m.isfile():
            n = m.name.replace("\\", "/").split("/")
            # Windows-hostile names: reserved device names, trailing dots/spaces, illegal chars, very long paths
            for part in n:
                low = part.split(".")[0].lower()
                if low in ("con", "prn", "aux", "nul") or (len(low) == 4 and low[:3] in ("com", "lpt") and low[3:].isdigit()) or part.endswith((" ", ".")) or any(c in part for c in '<>:"|?*'):
                    bad.append(m.name); break
            if len(m.name) > 240 and len(bad) < 1000: bad.append("LONG:" + m.name)
print("tar members:", tot, "| members under com/android/thememanager:", inpkg, "| Windows-hostile:", len(bad))
for b in bad[:12]: print("   ", b[:200])
print("extracted dir files now:", sum(len(f) for _, _, f in os.walk(os.path.join(D, "com.android.thememanager"))))
