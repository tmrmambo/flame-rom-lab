import os, re, json, csv
R = r"C:\Users\mujica\flame-lab"
idx = json.load(open(os.path.join(R, "analysis", "host_index.json"), encoding="utf-8"))
print("== hosts containing aigc / detect / fraud / engine in this image")
for h, v in sorted(idx.items()):
    if re.search(r"aigc|detect|fraud|antifraud|zhapian", h): print("  ", h, sorted({l.split()[0] if l else p for k, l, p in v})[:5])
print("\n== all vendor hosts of guardprovider and misightservice")
for pk in ("com.miui.guardprovider", "com.miui.misightservice"):
    hs = sorted(h for h, v in idx.items() if any(k == "apk" and l.split()[:1] == [pk] for k, l, p in v) and re.search(r"xiaomi|miui|mi\.com|mi-fds|micloud", h))
    print(pk, len(hs)); print("  ", hs[:40])
print("\n== Z2 report: misight / mcd / carrier sections")
t = open(os.path.join(R, "reports", "Z2", "report.md"), encoding="utf-8", errors="replace").read()
for k in ("misight", "mcd", "kryten", "trustonic", "simactivate", "mqsas", "install"):
    for m in list(re.finditer(k, t, re.I))[:2]:
        s = max(0, m.start() - 120); print(f"[{k}] ...", re.sub(r"\s+", " ", t[s:s + 520])); print()
