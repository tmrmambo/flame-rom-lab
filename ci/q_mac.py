import re, os
T = r"C:\Users\mujica\flame-lab\bundle\tree"
for rel in ("vendor/etc/selinux/vendor_mac_permissions.xml", "system_ext/etc/selinux/system_ext_mac_permissions.xml", "product/etc/selinux/product_mac_permissions.xml", "system/system/etc/selinux/plat_mac_permissions.xml"):
    p = os.path.join(T, *rel.split("/"))
    s = open(p, encoding="latin-1").read()
    print("=====", rel, len(s))
    for m in re.finditer(r'<signer signature="([0-9a-f]*)"\s*>(.*?)</signer>', s, re.S):
        sig, body = m.group(1), m.group(2)
        print("  signer hex len", len(sig), sig[:24] + "...", "->", re.sub(r"\s+", " ", body)[:200])
    for m in re.finditer(r'<default>(.*?)</default>', s, re.S): print("  default:", re.sub(r"\s+", " ", m.group(1))[:160])
    for m in re.finditer(r'<signer signature=""', s): print("  (empty-signature signer present)")
    if "mslg" in s: print("  contains mslg_app")
    if len(s) < 400: print("  RAW:", s)
