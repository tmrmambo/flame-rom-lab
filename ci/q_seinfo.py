import re, os, hashlib
T = r"C:\Users\mujica\flame-lab\bundle\tree"
s = open(os.path.join(T, "system", "system", "etc", "selinux", "plat_mac_permissions.xml"), encoding="latin-1").read()
for m in re.finditer(r'<signer signature="([0-9a-f]*)"\s*>(.*?)</signer>', s, re.S):
    sig = bytes.fromhex(m.group(1)); h = hashlib.sha256(sig).hexdigest()[:12]
    body = m.group(2)
    default = re.findall(r'^\s*<seinfo value="([^"]+)"\s*/>', re.sub(r"<package.*?</package>", "", body, flags=re.S).strip(), re.M)
    pk = re.findall(r'<package name="([^"]+)">\s*<seinfo value="([^"]+)"', body)
    print(f"signer cert-sha256[:12]={h} default_seinfo={default} packages={len(pk)} {pk[:6]}")
    if any("htmlviewer" in p for p, _ in pk): print("   -> htmlviewer listed explicitly:", [x for x in pk if "htmlviewer" in x[0]])
print()
# seapp_contexts: who gets which domain
for dp, dn, fn in os.walk(T):
    for f in fn:
        if "seapp_contexts" in f:
            p = os.path.join(dp, f); L = open(p, encoding="utf-8", errors="replace").read().split("\n")
            hits = [l for l in L if "htmlviewer" in l or "mslg" in l]
            print(os.path.relpath(p, T), len(L), "lines;", "htmlviewer/mslg lines:", hits[:6])
