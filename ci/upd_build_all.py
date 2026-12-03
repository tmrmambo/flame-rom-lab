import re, os
p = r"C:\Users\mujica\flame-lab\ci\build_all.py"
s = open(p, encoding="utf-8").read()
a = s.index("def verify(apk, sp):")
b = s.index("pkgs = args or")
new_verify = '''def verify(apk, sp):
    """Decode the OUTPUT apk and prove every patch of the spec is really in it.
    body patches : the method holds exactly the intended instructions.
    edit patches : for each edit, (a) when it deletes (replace == ""): the find pattern no longer matches; (b) when it replaces: the replacement lines appear
                   as a consecutive run in the method and the find pattern does not match any line that is not part of such a run. Multi-line finds are checked pairwise."""
    import tempfile
    t = tempfile.mkdtemp(dir=os.path.join(R, "tmp"))
    pa.decode(apk, os.path.join(t, "d"))
    dirs = sorted(d for d in os.listdir(os.path.join(t, "d")) if d.startswith("smali")); res = []
    for p in sp["patches"]:
        found = pa.find_class_file(os.path.join(t, "d"), dirs, p["class"]); label = p["class"] + "." + p["method"]
        if not found: res.append((label, False, "class missing in output")); continue
        s = open(found[1], encoding="utf-8").read()
        pat, ms = pa._method_span(s, p["method"], p["desc"])
        if len(ms) != 1: res.append((label, False, "method found %d times" % len(ms))); continue
        m = ms[0]; end = s.find("\\n.end method", m.end()); block = pa.instruction_lines(s[m.end():end])
        if "edits" not in p:
            ok, got = pa.check_method(s, p["method"], p["desc"], pa.body_for(p)[1]); res.append((label, ok, "ok" if ok else str(got)[:160])); continue
        problems = []
        for k, e in enumerate(p["edits"]):
            rep = [x.strip() for x in e["replace"].split("\\n")] if e["replace"] != "" else []
            runs = [i for i in range(len(block) - len(rep) + 1) if rep and block[i:i + len(rep)] == rep]
            if rep and not runs: problems.append("edit %d: replacement not present" % k)
            covered = set(j for i in runs for j in range(i, i + len(rep)))
            if "\\n" in e["find"]:
                r1, r2 = e["find"].split("\\n", 1)
                left = [i for i in range(len(block) - 1) if re.search(r1, block[i]) and re.search(r2, block[i + 1]) and i not in covered]
            else:
                left = [i for i, l in enumerate(block) if re.search(e["find"], l) and i not in covered]
            if left: problems.append("edit %d: pattern still matches %d line(s): %s" % (k, len(left), block[left[0]][:80]))
        res.append((label + " (edits)", not problems, "ok" if not problems else "; ".join(problems)))
    shutil.rmtree(t, ignore_errors=True); return res
'''
s = s[:a] + new_verify + s[b:]
open(p, "w", encoding="utf-8", newline="\n").write(s)
import ast; ast.parse(s); print("build_all.py updated, syntax ok")
