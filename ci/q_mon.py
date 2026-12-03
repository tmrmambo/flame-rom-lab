import os, csv, glob, re
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
print("== inventory: installers / monitors / permission managers")
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    p = r["package"]
    if re.search(r"packageinstaller|audiomonitor|lbe\.security|permissioncontroller|guardprovider|securitycenter|securityadd|securitycore|miui\.daemon|misight|bugreport|mqsas", p):
        print(f"  {p:48s} {r['part']}{r['path'].split('/')[-1]:34s} uid={r['sharedUserId'] or '-':22s} net={r['internet']} boot={r['boot_receiver']} pers={r['persistent']}")
print()
for f in sorted(glob.glob(os.path.join(R, "reports", "*", "ledger.csv"))) + [os.path.join(R, "analysis", "ledger_merged.csv")]:
    try:
        for r in csv.DictReader(open(f, encoding="utf-8", errors="replace")):
            t = (r.get("target") or "")
            if re.search(r"^com\.miui\.(global\.packageinstaller|audiomonitor)\b", t) or ("packageinstaller" in t and "com.miui" in t):
                print("[", os.path.relpath(f, R), "]", r.get("verdict"), "|", t[:70]); print("    ", re.sub(r"\s+", " ", (r.get("notes") or ""))[:600]); print("    EV:", re.sub(r"\s+", " ", (r.get("evidence") or ""))[:240])
    except Exception: pass
