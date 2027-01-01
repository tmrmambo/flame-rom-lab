import sys, tarfile, urllib.request, time

URL = "https://bkt-sgp-miui-ota-update-alisgp.oss-ap-southeast-1.aliyuncs.com/OS3.0.303.0.WGUINXM/flame_in_global_images_OS3.0.303.0.WGUINXM_20261010.0000.00_16.0_in_a8222f7a67.tgz"
WANT = {"images/boot.img", "images/vendor_boot.img", "images/dtbo.img"}
OUTDIR = r"C:\Users\mujica\flame-lab\ci_local\images"

import os
os.makedirs(OUTDIR, exist_ok=True)

start = time.time()
req = urllib.request.Request(URL)
resp = urllib.request.urlopen(req, timeout=60)

# wrap response so tarfile can read it as a stream; track bytes consumed for progress
class ProgressReader:
    def __init__(self, fp):
        self.fp = fp
        self.n = 0
        self.last_print = 0
    def read(self, size=-1):
        b = self.fp.read(size)
        self.n += len(b)
        now = time.time() - start
        if now - self.last_print > 10:
            print(f"[{now:6.1f}s] read {self.n/1e6:.1f} MB", flush=True)
            self.last_print = now
        return b

pr = ProgressReader(resp)
tf = tarfile.open(fileobj=pr, mode="r|gz")

found = {}
try:
    for member in tf:
        name = member.name
        # strip the leading top-level dir (tar --strip-components=1 equivalent)
        parts = name.split("/", 1)
        rel = parts[1] if len(parts) > 1 else parts[0]
        if rel in WANT:
            print(f"FOUND {rel} size={member.size} at t={time.time()-start:.1f}s", flush=True)
            f = tf.extractfile(member)
            outpath = os.path.join(OUTDIR, os.path.basename(rel))
            with open(outpath, "wb") as out:
                while True:
                    chunk = f.read(1024 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
            found[rel] = outpath
            if WANT.issubset(found.keys()):
                print("ALL WANTED FILES FOUND, stopping early.", flush=True)
                break
except Exception as e:
    print("ERROR during stream:", e, flush=True)
finally:
    print("DONE. found:", found, flush=True)
    print(f"total time {time.time()-start:.1f}s, total bytes read {pr.n/1e6:.1f} MB", flush=True)
