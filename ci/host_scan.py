import json, os, re, collections, csv, sys
R = r"C:\Users\mujica\flame-lab"
M = os.path.join(R, "bundle", "meta")
def load(fn):
    out = []
    for line in open(os.path.join(M, fn), encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line: continue
        try: out.append(json.loads(line))
        except Exception: pass
    return out
apk = load("apk_endpoints.jsonl"); jar = load("jar_endpoints.jsonl"); elf = load("elf_endpoints.jsonl")
print("records: apk", len(apk), "jar", len(jar), "elf", len(elf))
print("jar sample keys:", list(jar[0].keys()) if jar else None, "| elf sample keys:", list(elf[0].keys()) if elf else None)
def hostsof(r):
    hs = set(r.get("hosts") or [])
    for u in (r.get("urls") or []):
        m = re.match(r"[a-z]+://([^/:?#\s]+)", u)
        if m: hs.add(m.group(1).lower())
    return {h.strip(".").lower() for h in hs if h}
idx = collections.defaultdict(set)   # host -> {(kind, label)}
for kind, recs in (("apk", apk), ("jar", jar), ("elf", elf)):
    for r in recs:
        label = r.get("package") or r.get("path") or r.get("file") or "?"
        if kind != "apk" or not r.get("package"): label = (r.get("package") or "") + " " + (r.get("path") or r.get("file") or "")
        for h in hostsof(r): idx[h].add((kind, label.strip(), r.get("path") or r.get("file") or ""))
json.dump({h: sorted(v) for h, v in idx.items()}, open(os.path.join(R, "analysis", "host_index.json"), "w"), ensure_ascii=False)
print("distinct hosts:", len(idx))
SEEDS = ["api.ad.intl.xiaomi.com", "api.sec.intl.miui.com"]
for s in SEEDS:
    print("\n== SEED", s)
    for k, l, p in sorted(idx.get(s, [])): print("   ", k, l, "|", p)
