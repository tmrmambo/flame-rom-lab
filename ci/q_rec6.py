import os, re, json
R = r"C:\Users\mujica\flame-lab"
J = os.path.join(R, "jadx_src")
# 1 isGoogleDialerDeleted
p = os.path.join(J, "miui-framework", "sources", "miui", "telephony", "TelephonyManagerEx.java")
t = open(p, encoding="utf-8", errors="replace").read().split("\n")
for i, l in enumerate(t):
    if "isGoogleDialerDeleted" in l or "GoogleDialer" in l:
        print(f"TelephonyManagerEx.java:{i+1}: " + "\n".join(x.rstrip() for x in t[i:i+14])); print("....")
        break
# 2 config_call_recording values in resources of com.android.phone
base = os.path.join(J, "com.android.phone", "resources")
for dp, dn, fn in os.walk(base):
    for f in fn:
        if f.endswith(".xml") and "values" in dp:
            q = os.path.join(dp, f)
            s = open(q, encoding="utf-8", errors="replace").read()
            for m in re.finditer(r'name="(config_call_recording|config_call_stream_recording)"[^>]*>([^<]*)<', s):
                print("RES", os.path.relpath(q, base), m.group(1), "=", m.group(2))
# 3 incallui manifest meta-data global_call_recorder
for line in open(os.path.join(R, "bundle", "meta", "manifests.jsonl"), encoding="utf-8", errors="replace"):
    if '"com.android.incallui"' in line[:400] or "global_call_recorder" in line:
        try: d = json.loads(line)
        except Exception: continue
        s = json.dumps(d, ensure_ascii=False)
        if "global_call_recorder" in s:
            print("MANIFEST", d.get("package"), d.get("path"))
            for m in re.finditer(r'.{0,80}global_call_recorder.{0,100}', s): print("   ", m.group(0))
