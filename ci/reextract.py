import os, tarfile, sys, collections, traceback
from compression import zstd
R = r"C:\Users\mujica\flame-lab"
D = os.path.join(R, "jadx_src")
def reextract(label, src_dir):
    J = os.path.join(R, src_dir, label + ".tar.zst")
    ok = skipped = 0; errs = collections.Counter(); samples = []
    with zstd.open(J, "rb") as z, tarfile.open(fileobj=z, mode="r|") as t:
        for m in t:
            dest = os.path.join(D, *m.name.replace("\\", "/").split("/"))
            if m.isdir():
                os.makedirs(dest, exist_ok=True); continue
            if not m.isfile():
                skipped += 1; continue
            if os.path.exists(dest) and os.path.getsize(dest) == m.size:
                ok += 1; continue
            try:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                f = t.extractfile(m)
                with open(dest, "wb") as o: o.write(f.read())
                ok += 1
            except Exception as e:
                errs[type(e).__name__ + ":" + str(e)[:60]] += 1
                if len(samples) < 6: samples.append(m.name[:170])
    n = sum(len(f) for _, _, f in os.walk(os.path.join(D, label)))
    print(f"{label}: ok={ok} skipped_nonfiles={skipped} errors={sum(errs.values())} files_now={n}")
    for k, v in errs.most_common(5): print("   ", v, k)
    for s in samples: print("    e.g.", s)
for label, d in (("com.android.thememanager", "jadx_out4"),):
    reextract(label, d)
print("thememanager own package present:", os.path.isdir(os.path.join(D, "com.android.thememanager", "sources", "com", "android", "thememanager")))
