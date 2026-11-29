import os, re, json, csv
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
# 1) the 8 permissions defined by com.xiaomi.bluetooth
defined = []
for line in open(os.path.join(R, "bundle", "meta", "manifests.jsonl"), encoding="utf-8"):
    try: o = json.loads(line)
    except Exception: continue
    if o.get("package") == "com.xiaomi.bluetooth":
        defined = [d if isinstance(d, str) else d.get("name", "") for d in (o.get("defined_perms") or [])]
        break
print("permissions defined by com.xiaomi.bluetooth:", defined)
# 2) APEX Bluetooth manifest: references to com.xiaomi.bluetooth or to those permissions
mp = os.path.join(R, "bundle_apex", "manifests", "system.com.android.bt", "app", "Bluetooth@BP2A.250605.031.A3", "Bluetooth.apk.txt")
print("\nAPEX Bluetooth manifest:", os.path.exists(mp), os.path.getsize(mp) if os.path.exists(mp) else "")
hits = 0
if os.path.exists(mp):
    for i, l in enumerate(open(mp, encoding="utf-8", errors="replace"), 1):
        if "com.xiaomi.bluetooth" in l or any(p and p in l for p in defined):
            hits += 1; print(f"  {i}: {l.strip()[:170]}")
print("  references to the Xiaomi extension or its permissions:", hits)
# 3) same check in the APEX components table and in the APEX jars (service-bluetooth etc.)
for line in open(os.path.join(R, "bundle_apex", "meta", "components.tsv"), encoding="utf-8"):
    if "com.xiaomi.bluetooth" in line: print("  apex component row mentions it:", line[:160])
for fn in ("jar_endpoints.jsonl", "elf_endpoints.jsonl", "apk_endpoints.jsonl"):
    p = os.path.join(R, "bundle_apex", "meta", fn)
    if os.path.exists(p):
        n = sum(1 for l in open(p, encoding="utf-8") if "com.xiaomi.bluetooth" in l)
        print(f"  bundle_apex/meta/{fn}: {n} rows mention com.xiaomi.bluetooth")
# 4) system-side Java: who in services / framework-level code mentions it (non-list uses)
print("\nservices.jar (AOSP BluetoothManagerService lives in the bluetooth APEX service-bluetooth.jar, not here):")
n = 0
base = os.path.join(R, "jadx_src", "services", "sources")
for dp, dn, fn in os.walk(base):
    for f in fn:
        if not f.endswith(".java"): continue
        try: t = open(os.path.join(dp, f), encoding="utf-8", errors="replace").read()
        except OSError: continue
        if "com.xiaomi.bluetooth" in t: n += 1; print("   ", os.path.join(dp, f)[len(base) + 1:])
print("  files in services.jar mentioning it:", n)
# 5) privapp / sysconfig / default-permission entries and the overlay that target it
print("\nxml entries naming the package:")
for dp, dn, fn in os.walk(os.path.join(R, "bundle", "tree")):
    for f in fn:
        if not f.endswith(".xml"): continue
        p = os.path.join(dp, f)
        try:
            for i, l in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
                if "com.xiaomi.bluetooth" in l: print(f"   {p[len(R)+13:]}:{i}: {l.strip()[:130]}")
        except OSError: pass
