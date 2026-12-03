import os, re, csv
R = r"C:\Users\mujica\flame-lab"
print("dialer-ish packages in inventory:")
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if re.search(r"dialer|incallui|telecom|contacts|phone|recorder|callrec|voicerec|speech|tts", r["package"], re.I):
        print(f"  {r['package']:46s} {r['part']}{r['path']}")
# text config hits
T = os.path.join(R, "bundle", "tree")
pat = re.compile(rb"call_?record|CallRecord|callrecord|support_call_record|call_recording", re.I)
print("\nconfig/text files mentioning call record:")
n = 0
for dp, dn, fn in os.walk(T):
    for f in fn:
        if not f.lower().endswith((".xml", ".json", ".prop", ".rc", ".conf", ".txt", ".cfg", ".xml.bak", ".sh")) and f not in ("build.prop",): continue
        p = os.path.join(dp, f)
        try:
            if os.path.getsize(p) > 3_000_000: continue
            b = open(p, "rb").read()
        except Exception: continue
        m = pat.search(b)
        if m:
            i = m.start(); ctx = b[max(0, i - 90): i + 140].decode("utf-8", "replace").replace("\n", " ").replace("\r", "")
            print("  ", os.path.relpath(p, T), "::", ctx[:230]); n += 1
            if n > 40: break
    if n > 40: break
