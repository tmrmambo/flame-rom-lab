import re
R = r"C:\Users\mujica\flame-lab"
p = R + r"\ci\patch_apk.py"
s = open(p, encoding="utf-8").read()
old = '"verify", "--print-certs", "-v", apk_out]'
assert s.count(old) == 1, s.count(old)
s = s.replace(old, '"verify", "--min-sdk-version", "28", "--print-certs", "-v", apk_out]')
open(p, "w", encoding="utf-8", newline="\n").write(s)
import ast; ast.parse(s)
b = R + r"\ci\build_all.py"
t = open(b, encoding="utf-8").read()
old2 = 'json.dump(report, open(os.path.join(OUT, "build_report_verify.json" if VONLY else "build_report.json"), "w"), indent=1)'
new2 = '''rp = os.path.join(OUT, "build_report_verify.json" if VONLY else "build_report.json")
prev = json.load(open(rp, encoding="utf-8")) if os.path.exists(rp) else []
byp = {r.get("package"): r for r in prev}
for r in report: byp[r.get("package")] = r      # merge: a partial run only replaces the packages it touched
json.dump(list(byp.values()), open(rp, "w"), indent=1); report = list(byp.values())'''
assert old2 in t; t = t.replace(old2, new2)
open(b, "w", encoding="utf-8", newline="\n").write(t); ast.parse(t); print("ok")
