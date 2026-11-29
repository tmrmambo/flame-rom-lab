import os, re, sys
roots = [r"C:\Users\mujica\flame-lab\bundle", r"C:\Users\mujica\flame-lab\bundle_boot", r"C:\Users\mujica\flame-lab\bundle_apex", r"C:\Users\mujica\flame-lab\recovery_out", r"C:\Users\mujica\flame-lab\strings_out"]
pats = [b"lock_region", b"customized.region", b"customized_region", b"androidboot.lock", b"ro.boot.hwc", b"ro.boot.hwcountry"]
hits = {}
nfiles = 0
for root in roots:
    for dp, dn, fn in os.walk(root):
        for f in fn:
            p = os.path.join(dp, f)
            try:
                if os.path.getsize(p) > 200_000_000: continue
                data = open(p, "rb").read()
            except Exception:
                continue
            nfiles += 1
            for pat in pats:
                if pat in data:
                    hits.setdefault(pat.decode(), []).append(p.replace(r"C:\Users\mujica\flame-lab\\", ""))
print("files scanned:", nfiles)
for k, v in hits.items():
    print("==", k, len(v))
    for x in v[:25]:
        print("  ", x)
