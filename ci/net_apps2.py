import csv, os, re, collections, json
R = r"C:\Users\mujica\flame-lab"
res = json.load(open(os.path.join(R, "analysis", "net_apps.json"), encoding="utf-8"))
cert = {}
for r in csv.DictReader(open(os.path.join(R, "certs_out", "apk_certs.tsv"), encoding="utf-8"), delimiter="\t"):
    cert[r["apk"]] = (r.get("sha256") or "")[:8]
PLAT = "c9009d01"
SIGN_ROUND = ["SA", "SB", "SC1", "SC2", "SD", "SE1", "SE2"]

def latest(v):
    d = {}
    for t in v.split(";"):
        if "=" in t:
            a, b = t.split("=", 1); d.setdefault(a, set()).add(b)
    for k in reversed(SIGN_ROUND):
        if k in d: return k, sorted(d[k])
    if "round1" in d: return "round1", sorted(d["round1"])
    return "", []

def cls(x):
    src, ver = latest(x["verdicts"])
    ver = set(ver)
    plan = x["plan"].split(":")[1] if x["plan"] else ""
    if ver & {"MUST-MODIFY"}: return "C-needs-modify/neutralize", src, ver
    if ver & {"NEUTRALIZE"}: return "B-neutralize (keep pkg)", src, ver
    if ver & {"DELETE-OK", "DELETE-GUARDED"} : return "A-delete (static-judged)", src, ver
    if ver & {"REMOVE"}: return "A-delete (round1 judge)", src, ver
    if ver & {"PATCH", "STUB", "DISABLE"}: return "B-neutralize (keep pkg)", src, ver
    if ver & {"KEEP"}: return "K-keep", src, ver
    if ver & {"UNSURE", "HOLD"}: return "U-unsure", src, ver
    if plan in ("REMOVE",): return "A-delete (plan only)", src, ver
    if plan in ("PATCH", "STUB", "DISABLE"): return "B-neutralize (keep pkg)", src, ver
    if plan in ("UNSURE", "HOLD"): return "U-unsure", src, ver
    return "N-not judged", src, ver

out = []
for x in res:
    if x["vendor"] in ("Google", "Qualcomm"): continue
    key = x["part"] + x["path"]
    sig = cert.get(key, "")
    c, src, ver = cls(x)
    out.append(dict(x, cls=c, src=src, ver=",".join(sorted(ver)), plat=(sig == PLAT), sig=sig))
print("scope (Xiaomi + AOSP-ish + third-party networked):", len(out))
print(dict(collections.Counter(o["cls"] for o in out)))
print("platform-signed among them:", sum(o["plat"] for o in out))
print()
print("class x platform-signed:")
for c in sorted(set(o["cls"] for o in out)):
    s = [o for o in out if o["cls"] == c]
    print(f"  {c:32s} total {len(s):3d}  platform-signed {sum(o['plat'] for o in s):3d}  boot-receiver {sum(1 for o in s if o['boot']=='1'):3d}")
json.dump(out, open(os.path.join(R, "analysis", "net_apps_class.json"), "w", encoding="utf-8"), ensure_ascii=False)
print()
for c in ["N-not judged", "U-unsure", "C-needs-modify/neutralize", "B-neutralize (keep pkg)", "K-keep"]:
    s = [o for o in out if o["cls"] == c]
    print(f"== {c} ({len(s)})")
    for o in sorted(s, key=lambda o: o["pkg"]):
        print(f"   {o['pkg']:55s} {o['vendor'][:6]:6s} {'PLAT' if o['plat'] else '    '} {o['kind']:8s} uid={o['uid'] or '-':22s} urls={o['n_urls']:>4s} src={o['src'] or '-':6s} {o['ver']}")
