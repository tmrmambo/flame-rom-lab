import json, os
R = r"C:\Users\mujica\flame-lab"
M = os.path.join(R, "bundle", "meta", "elf_endpoints.jsonl")
want = ("/bin/mcd", "/bin/misight", "/bin/hypsys_system", "/bin/hypsys_vendor", "/bin/mrmd", "/bin/dlsc", "system_perf_init", "micharge")
for line in open(M, encoding="utf-8"):
    try: r = json.loads(line)
    except Exception: continue
    p = r.get("path", "")
    if any(p.endswith(w) or w in p for w in want):
        print("==", r["part"], p, "| n_urls", r.get("n_urls"))
        for u in (r.get("urls") or [])[:25]: print("   url:", u)
        print("   hosts:", (r.get("hosts") or [])[:25])
        print("   so_refs:", (r.get("so_refs") or [])[:12])
        print("   trackers:", r.get("trackers"))
