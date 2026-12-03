import os, re
R = r"C:\Users\mujica\flame-lab"
J = os.path.join(R, "jadx_src")
base = os.path.join(J, "com.android.phone", "resources")
print("resources top:", os.listdir(base)[:20])
cnt = 0; vals = []
for dp, dn, fn in os.walk(base):
    for f in fn:
        cnt += 1
        if "values" in dp and f.endswith(".xml"): vals.append(os.path.join(dp, f))
print("files in resources:", cnt, "| values xml:", len(vals), vals[:6])
# any occurrence of the name anywhere in phone label (all file types)
n = 0
for dp, dn, fn in os.walk(os.path.join(J, "com.android.phone")):
    for f in fn:
        p = os.path.join(dp, f)
        try:
            if os.path.getsize(p) > 4_000_000: continue
            s = open(p, encoding="utf-8", errors="replace").read()
        except Exception: continue
        if "config_call_recording" in s and f != "R.java":
            for m in re.finditer(r".{0,100}config_call_recording.{0,100}", s):
                print(os.path.relpath(p, os.path.join(J, "com.android.phone")), "::", m.group(0).strip()[:220]); n += 1
                if n > 8: break
    if n > 8: break
# overlays: which overlay labels exist in jadx_src?
print("overlay labels with src:", [d for d in os.listdir(J) if "overlay" in d.lower()])
# manifests: incallui meta-data
import json
for line in open(os.path.join(R, "bundle", "meta", "manifests.jsonl"), encoding="utf-8", errors="replace"):
    if '"package": "com.android.incallui"' in line:
        d = json.loads(line); print("incallui manifest keys:", list(d.keys())); 
        s = json.dumps(d, ensure_ascii=False)
        i = s.find("meta"); print("meta field:", s[i-20:i+500] if i >= 0 else "none")
        break
