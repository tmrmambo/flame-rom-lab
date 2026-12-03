import os, subprocess, hashlib, csv, sys, textwrap
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
OSSL = r"C:\Program Files\Git\usr\bin\openssl.exe"
K = os.path.join(R, "keys"); os.makedirs(K, exist_ok=True)
# 1. never let the key reach git
gi = os.path.join(R, ".gitignore"); g = open(gi, encoding="utf-8").read()
for line in ("keys/", "*.pk8", "*.pem", "*.p12", "*.jks", "*.keystore"):
    if line not in g.split("\n"): g += ("" if g.endswith("\n") else "\n") + line + "\n"
open(gi, "w", encoding="utf-8", newline="\n").write(g)
key_pem = os.path.join(K, "flame_key.pem"); cert_pem = os.path.join(K, "flame_cert.pem")
cert_der = os.path.join(K, "flame_cert.der"); pk8 = os.path.join(K, "flame_key.pk8")
def run(*a):
    r = subprocess.run([OSSL] + list(a), capture_output=True, text=True)
    if r.returncode: print("openssl error:", r.stderr[:400]); sys.exit(1)
    return r.stdout
if not os.path.exists(key_pem):
    run("req", "-x509", "-newkey", "rsa:4096", "-sha256", "-days", "10950", "-nodes", "-keyout", key_pem, "-out", cert_pem,
        "-subj", "/CN=flame-lab local signing/O=owner/C=SG")
    run("x509", "-in", cert_pem, "-outform", "DER", "-out", cert_der)
    run("pkcs8", "-topk8", "-inform", "PEM", "-outform", "DER", "-in", key_pem, "-out", pk8, "-nocrypt")
    print("generated new key")
else:
    print("key already exists, reusing")
der = open(cert_der, "rb").read()
dig = hashlib.sha256(der).hexdigest().upper()
digest = ":".join(dig[i:i + 2] for i in range(0, len(dig), 2))
print("cert DER bytes:", len(der), "\nsha256 (allowlist format):", digest)
# 2. partitions of the packages to be patched
PK = ["com.android.camera", "com.android.settings", "com.android.thememanager", "com.miui.core", "com.miui.home", "com.miui.securitycenter",
      "com.miui.securitycore", "com.xiaomi.misettings", "com.xiaomi.phone", "miui.systemui.plugin"]
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
print()
rows = []
for p in PK:
    r = inv[p]; part = r["part"]; path = r["path"]
    rows.append((p, part, path, r["sharedUserId"] or "-"))
    print(f"{p:28s} {part}{path:60s} uid={r['sharedUserId'] or '-'}")
# 3. allowlist xml (EMPTY entries: no <permission> children => all signature permissions + may join uid)
def xml(pk_list):
    s = '<?xml version="1.0" encoding="utf-8"?>\n<!-- flame-lab: self-signed replacements of patched system apps. Empty entry = all signature permissions + shared-uid join + platform flag + platform seinfo -->\n<permissions>\n'
    for p in pk_list: s += f'    <customized-permissions package="{p}" sha256-cert-digest="{digest}"/>\n'
    return s + "</permissions>\n"
os.makedirs(os.path.join(R, "analysis", "signing"), exist_ok=True)
sx = [p for p, part, path, uid in rows]
prod = [p for p, part, path, uid in rows if part in ("product", "mi_ext")]
open(os.path.join(R, "analysis", "signing", "system_ext_flame_customized.xml"), "w", encoding="utf-8", newline="\n").write(xml(sx))
open(os.path.join(R, "analysis", "signing", "product_flame_customized.xml"), "w", encoding="utf-8", newline="\n").write(xml(prod))
open(os.path.join(R, "analysis", "signing", "cert_digest.txt"), "w").write(digest + "\n")
print("\nwrote analysis\\signing\\system_ext_flame_customized.xml (", len(sx), "entries ) and product_flame_customized.xml (", len(prod), "entries )")
