import os, re
R = r"C:\Users\mujica\flame-lab\btapex_out"
def find(name):
    for dp, dn, fn in os.walk(os.path.join(R, "matched")):
        if name in fn: return os.path.join(dp, name)
p = find("ScanController.java"); L = open(p, encoding="utf-8", errors="replace").read().splitlines()
print("ScanController lines:", len(L))
for a, b in ((758, 782),):
    for j in range(a - 1, b): print(f"{j+1:5d}: {L[j].rstrip()[:210]}")
print("\n== every reference to AppleScan / apple in ScanController")
for i, l in enumerate(L, 1):
    if re.search(r"AppleScan|apple|Airpods|onAppleScanResult", l, re.I): print(f"{i:5d}: {l.strip()[:200]}")
# JNI side: the .so is not decompilable here; which Java method does native call? look in the gatt/scan JNI string tables of the apex job (payload files list)
print("\n== payload files with 'scan' or 'gatt' in the native libs list")
pf = os.path.join(R, "payload_files.txt")
for l in open(pf, encoding="utf-8"):
    if re.search(r"\.so$|jni", l, re.I): print("  ", l.strip())
# does any other code guard against the missing provider? search for a try/catch wrapper or provider existence checks
print("\n== provider existence checks anywhere in the APEX sources")
n = 0
for dp, dn, fn in os.walk(os.path.join(R, "matched")):
    for f in fn:
        t = open(os.path.join(dp, f), encoding="utf-8", errors="replace").read()
        for m in re.finditer(r"(resolveContentProvider|acquireContentProviderClient|acquireUnstableContentProviderClient|isProviderAvailable|resolveContentProviderAsUser)", t):
            n += 1; print("  ", f, m.group(0))
print("  count:", n)
