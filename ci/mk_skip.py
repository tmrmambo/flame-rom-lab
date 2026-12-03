import csv, os
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
out = ["# directories skipped by the firmware sweep: Google apps (the owner does not touch them) and big browser/webview payloads. part + path of the apk's directory."]
n = 0
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    p = r["package"]
    if p.startswith(("com.google.", "com.android.vending", "com.android.chrome", "com.android.webview")) or "webview" in r["path"].lower() or "trichrome" in r["path"].lower():
        d = os.path.dirname(r["part"] + r["path"]).replace("\\", "/")
        if d.split("/")[-1] not in ("app", "priv-app", "data-app", "framework", "overlay") and d not in out: out.append(d); n += 1   # never skip a whole app root like product/app
open(os.path.join(R, "analysis", "sweep_skip.txt"), "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
print("skip dirs:", n)
for d in out[1:8]: print("  ", d)
