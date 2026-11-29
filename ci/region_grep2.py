import os, sys
pats = [b"cust_prop_white_keys_list", b"cust.prop", b"customized.region", b"lock_region", b"androidboot.lock", b"androidboot.hwc", b"cust_variant"]
roots = [r"C:\Users\mujica\flame-lab\bundle\tree", r"C:\Users\mujica\flame-lab\bundle_boot", r"C:\Users\mujica\flame-lab\strings_out"]
skip_dirs = set()
# 1) native/binary + text files in bundle tree that mention the cust prop machinery (excluding the 226 cust/<xx>/cust.prop themselves)
res = {}
for root in roots:
    for dp, dn, fn in os.walk(root):
        if os.sep + "etc" + os.sep + "cust" + os.sep in dp + os.sep: continue
        for f in fn:
            p = os.path.join(dp, f)
            try:
                if os.path.getsize(p) > 300_000_000: continue
                d = open(p, "rb").read()
            except Exception:
                continue
            for pat in pats:
                if pat in d:
                    res.setdefault(pat.decode(), []).append(p.split("flame-lab\\")[1])
for k, v in res.items():
    print("==", k, len(v))
    for x in v[:20]: print("   ", x)
# 2) are there any ELF binaries in bundle (tree has files or only listings?)
n = 0; elf = 0
for dp, dn, fn in os.walk(r"C:\Users\mujica\flame-lab\bundle\tree"):
    for f in fn:
        n += 1
print("files in bundle\\tree:", n)
print("bundle_boot contents:")
for dp, dn, fn in os.walk(r"C:\Users\mujica\flame-lab\bundle_boot"):
    for f in fn: print("  ", os.path.join(dp, f).split("flame-lab\\")[1], os.path.getsize(os.path.join(dp, f)))
