import os
R = r"C:\Users\mujica\flame-lab"
a = open(os.path.join(R, "out", "HTMLViewer_patched.apk"), "rb").read()
b = open(os.path.join(R, "imgtest_out", "dumped.apk"), "rb").read()
o = open(os.path.join(R, "apks_out", "apk", "system", "system", "priv-app", "HTMLViewer", "HTMLViewer.apk"), "rb").read()
print("sizes", len(a), len(b), len(o))
BS = 4096
nb = (len(a) + BS - 1) // BS
bad = [i for i in range(nb) if a[i * BS:(i + 1) * BS] != b[i * BS:(i + 1) * BS]]
print("blocks total", nb, "differing", len(bad))
if bad:
    print("first/last differing block:", bad[0], bad[-1])
    # contiguous runs
    runs = []; s = bad[0]; p = bad[0]
    for x in bad[1:]:
        if x != p + 1: runs.append((s, p)); s = x
        p = x
    runs.append((s, p)); print("runs:", runs[:20], "n runs", len(runs))
    # does the dumped block i equal patched block j (permutation) or original block?
    blk = lambda d, i: d[i * BS:(i + 1) * BS]
    idx = {}
    for j in range(nb): idx.setdefault(blk(a, j), []).append(j)
    shown = 0
    for i in bad[:6]:
        m = idx.get(blk(b, i)); mo = None
        print(f"  block {i}: dumped equals patched block {m[:3] if m else None}; equals original block {i}: {blk(b, i) == blk(o, i)}")
