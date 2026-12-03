import re
p = r"C:\Users\mujica\flame-lab\ci\build_all.py"
s = open(p, encoding="utf-8").read()
# 1. normalising comparison for body patches inside verify()
old = '''        if "edits" not in p:
            ok, got = pa.check_method(s, p["method"], p["desc"], pa.body_for(p)[1]); res.append((label, ok, "ok" if ok else str(got)[:160])); continue'''
new = '''        if "edits" not in p:
            norm = lambda L: [re.sub(r":[A-Za-z_0-9]+", ":L", x) for x in L]   # baksmali renames labels (:skip -> :cond_0)
            exp = [l for l in pa.body_for(p)[1] if l and not l.startswith((".", "#", ":"))]
            ok = norm(block) == norm(exp); res.append((label, ok, "ok" if ok else "got %s" % str(block)[:200])); continue'''
assert old in s
s = s.replace(old, new)
# 2. --verify-only
s = s.replace('VERIFY = "--verify" in sys.argv; NOSIGN = "--no-sign" in sys.argv', 'VERIFY = "--verify" in sys.argv or "--verify-only" in sys.argv; NOSIGN = "--no-sign" in sys.argv; VONLY = "--verify-only" in sys.argv')
old2 = '''    t0 = time.time(); print(f"== {pkg}: {len(sp['patches'])} patches, {os.path.getsize(src)/1e6:.1f} MB", flush=True)
    cmd = '''
new2 = '''    t0 = time.time(); print(f"== {pkg}: {len(sp['patches'])} patches, {os.path.getsize(src)/1e6:.1f} MB", flush=True)
    if VONLY:
        if not os.path.exists(dst): print("   no built output", dst); report.append({"package": pkg, "error": "no output"}); continue
        v = verify(dst, sp); good = all(ok for _, ok, _ in v)
        print("   verify:", "ALL OK" if good else [x for x in v if not x[1]], flush=True)
        report.append({"package": pkg, "sha256": sha(dst), "new_size": os.path.getsize(dst), "patches": len(sp["patches"]), "verify": v, "verified_all": good}); continue
    cmd = '''
assert old2 in s
s = s.replace(old2, new2)
s = s.replace('json.dump(report, open(os.path.join(OUT, "build_report.json"), "w"), indent=1)', 'json.dump(report, open(os.path.join(OUT, "build_report_verify.json" if VONLY else "build_report.json"), "w"), indent=1)')
open(p, "w", encoding="utf-8", newline="\n").write(s)
import ast; ast.parse(s); print("build_all.py patched, syntax ok")
