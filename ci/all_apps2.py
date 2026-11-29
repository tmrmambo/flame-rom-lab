import csv, json, os, re, collections
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
exec(open(os.path.join(R, "ci", "all_apps.py"), encoding="utf-8").read().split("# --- classification")[0])  # reuse loaders (inv, cert, led, PLAN, ORDER)
def final(pkg):
    src = led.get(pkg, {})
    for tag in reversed(ORDER):
        if tag in src: return (tag, src[tag])
    if pkg in PLAN: return ("plan", PLAN[pkg])
    return None
def bucket(v):
    if v is None: return "NOT-JUDGED"
    v = v[1]
    return {"DELETE-OK":"DELETE","DELETE-GUARDED":"DELETE (guarded callers)","REMOVE":"DELETE (guarded callers)","NEUTRALIZE":"KEEP+NEUTRALIZE","PATCH":"KEEP+NEUTRALIZE","STUB":"KEEP+NEUTRALIZE","DISABLE":"KEEP+NEUTRALIZE","MUST-MODIFY":"KEEP+NEUTRALIZE","KEEP":"KEEP","UNSURE":"UNSURE","HOLD":"UNSURE"}.get(v, "UNSURE")
def vendor(p):
    if re.match(r"(com\.qualcomm|com\.qti|vendor\.qti|org\.codeaurora|com\.quicinc|qti\.)", p): return "Qualcomm"
    if re.match(r"(com\.google|com\.android\.vending|com\.android\.chrome)", p): return "Google"
    return "Xiaomi/AOSP/other"
# replacements that already exist in the firmware (Google / AOSP)
want = {"dialer":r"dialer", "contacts":r"contacts", "messages":r"messag|mms", "calendar":r"calendar", "clock":r"deskclock|clock", "camera":r"camera", "gallery/photos":r"gallery|photos", "files":r"documentsui|files|filemanager", "calculator":r"calculator", "keyboard":r"inputmethod|latin|gboard", "browser":r"chrome|browser", "launcher":r"launcher|quickstep|home$", "notes":r"notes|keep", "recorder":r"recorder", "weather":r"weather", "print":r"print", "htmlviewer":r"htmlviewer"}
print("== replacements present (non-Xiaomi) in firmware")
for k, rx in want.items():
    hit = [r["package"] for r in inv if re.search(rx, r["package"], re.I) and not re.match(r"(com\.miui|com\.xiaomi|com\.mi\.|miui)", r["package"])]
    print(f"  {k:14s}", sorted(set(hit))[:8])
rows = []
for r in inv:
    p = r["package"]; v = final(p); b = bucket(v)
    rows.append([p, vendor(p), r["part"], r["path"], "Y" if r["internet"] == "1" else "", "PLATFORM" if cert.get(r["part"]+r["path"]) == PLAT else cert.get(r["part"]+r["path"], ""), r["sharedUserId"], b, (v[0]+":"+v[1]) if v else ""])
rows.sort(key=lambda x: (x[7], x[1], x[0]))
w = csv.writer(open(r"C:\Users\mujica\Pictures\flame\all_apps_status.csv", "w", newline="", encoding="utf-8-sig"))
w.writerow(["package","vendor","partition","path","internet","signer","sharedUid","status","source:verdict"]); w.writerows(rows)
c = collections.Counter((x[1] == "Xiaomi/AOSP/other", x[4] == "Y", x[7]) for x in rows)
print("\n== counts: (ours, networked, status)")
for k, n in sorted(c.items()): print("  ", k, n)
print("\n== non-networked, NOT-JUDGED / UNSURE (ours)")
for x in rows:
    if x[1] == "Xiaomi/AOSP/other" and not x[4] and x[7] in ("NOT-JUDGED", "UNSURE"):
        print("  ", x[0], x[5][:8], x[6], x[7])
