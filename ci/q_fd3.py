import os, re, json
R = r"C:\Users\mujica\flame-lab"
# finddevice manifest: the service(s) other packages bind to, their permission / exported state
for line in open(os.path.join(R, "bundle", "meta", "manifests.jsonl"), encoding="utf-8", errors="replace"):
    if '"package": "com.xiaomi.finddevice"' in line:
        d = json.loads(line)
        print("sharedUserId", d.get("sharedUserId"), "persistent", d.get("persistent"), "app_class", d.get("app_class"))
        comps = d.get("components") or {}
        for kind, lst in (comps.items() if isinstance(comps, dict) else []):
            print("==", kind, len(lst))
            for c in lst:
                if isinstance(c, dict):
                    print("   ", c.get("name"), "| exported", c.get("exported"), "| perm", c.get("permission"), "| enabled", c.get("enabled"), "| actions", (c.get("actions") or c.get("filters") or "")[:3] if isinstance(c.get("actions") or c.get("filters") or "", list) else "")
                else: print("   ", c)
        break
