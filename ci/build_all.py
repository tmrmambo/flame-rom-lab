#!/usr/bin/env python3
"""build_all.py [pkg ...] [--verify] [--no-sign]
For every spec analysis\\patches\\<package>.json (or the packages named): patch + sign the ORIGINAL apk from apks_out\\apk\\<part><path>
into out\\build\\<package>.apk, record sha256/size, and with --verify re-decode the OUTPUT and prove that every patch of the spec is in it
(body patches: the method holds exactly the intended instructions; edit patches: the 'find' pattern no longer matches in that method).
Writes out\\build\\build_report.json. Never prints key material."""
import os, sys, json, csv, re, hashlib, subprocess, importlib.util, shutil, zipfile, time
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
spec = importlib.util.spec_from_file_location("pa", os.path.join(R, "ci", "patch_apk.py")); pa = importlib.util.module_from_spec(spec); spec.loader.exec_module(pa)
args = [a for a in sys.argv[1:] if not a.startswith("--")]; VERIFY = "--verify" in sys.argv or "--verify-only" in sys.argv; NOSIGN = "--no-sign" in sys.argv; VONLY = "--verify-only" in sys.argv
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
OUT = os.path.join(R, "out", "build"); os.makedirs(OUT, exist_ok=True)
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()
def orig_path(pkg):
    r = inv[pkg]; return os.path.join(R, "apks_out", "apk", r["part"], *r["path"].lstrip("/").split("/")), r
def verify(apk, sp):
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
        m = ms[0]; end = s.find("\n.end method", m.end()); block = pa.instruction_lines(s[m.end():end])
        if "edits" not in p:
            norm = lambda L: [re.sub(r":[A-Za-z_0-9]+", ":L", x) for x in L]   # baksmali renames labels (:skip -> :cond_0)
            exp = [l for l in pa.body_for(p)[1] if l and not l.startswith((".", "#", ":"))]
            ok = norm(block) == norm(exp); res.append((label, ok, "ok" if ok else "got %s" % str(block)[:200])); continue
        problems = []
        nl = lambda x: re.sub(r":[A-Za-z_0-9]+", ":L", x)          # baksmali renames labels (:p2_off -> :cond_3)
        blockn = [nl(x) for x in block]
        for k, e in enumerate(p["edits"]):
            rep = [nl(x.strip()) for x in e["replace"].split("\n") if x.strip() and not x.strip().startswith(":")] if e["replace"] != "" else []
            runs = [i for i in range(len(blockn) - len(rep) + 1) if rep and blockn[i:i + len(rep)] == rep]
            if rep and not runs: problems.append("edit %d: replacement not present" % k)
            covered = set(j for i in runs for j in range(i, i + len(rep)))
            if "\n" in e["find"]:
                r1, r2 = e["find"].split("\n", 1)
                left = [i for i in range(len(block) - 1) if re.search(r1, block[i]) and re.search(r2, block[i + 1]) and i not in covered]
            else:
                left = [i for i, l in enumerate(block) if re.search(e["find"], l) and i not in covered]
            if left: problems.append("edit %d: pattern still matches %d line(s): %s" % (k, len(left), block[left[0]][:80]))
        res.append((label + " (edits)", not problems, "ok" if not problems else "; ".join(problems)))
    shutil.rmtree(t, ignore_errors=True); return res
pkgs = args or sorted(os.path.splitext(f)[0] for f in os.listdir(os.path.join(R, "analysis", "patches")) if f.endswith(".json"))
report = []
for pkg in pkgs:
    sp = json.load(open(os.path.join(R, "analysis", "patches", pkg + ".json"), encoding="utf-8"))
    if sp.get("skip"): print("skip", pkg, sp.get("skip")); continue
    src, r = orig_path(sp.get("package", pkg)); dst = os.path.join(OUT, sp.get("package", pkg) + ".apk")
    if not os.path.exists(src): print("MISSING original", src); report.append({"package": pkg, "error": "original apk missing"}); continue
    t0 = time.time(); print(f"== {pkg}: {len(sp['patches'])} patches, {os.path.getsize(src)/1e6:.1f} MB", flush=True)
    if VONLY:
        if not os.path.exists(dst): print("   no built output", dst); report.append({"package": pkg, "error": "no output"}); continue
        v = verify(dst, sp); good = all(ok for _, ok, _ in v)
        print("   verify:", "ALL OK" if good else [x for x in v if not x[1]], flush=True)
        report.append({"package": pkg, "sha256": sha(dst), "new_size": os.path.getsize(dst), "patches": len(sp["patches"]), "verify": v, "verified_all": good}); continue
    cmd = [sys.executable, os.path.join(R, "ci", "patch_apk.py"), src, os.path.join(R, "analysis", "patches", pkg + ".json"), dst, "--cache"] + (["--no-sign"] if NOSIGN else [])
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0: print(p.stdout[-1200:], p.stderr[-800:]); report.append({"package": pkg, "error": "patch tool failed"}); continue
    zo = zipfile.ZipFile(src); zn = zipfile.ZipFile(dst)
    A = {i.filename: i for i in zo.infolist()}; B = {i.filename: i for i in zn.infolist()}
    diff = sorted(n for n in A if n in B and (A[n].CRC != B[n].CRC or A[n].compress_type != B[n].compress_type))
    row = {"package": pkg, "part": r["part"], "path": r["path"], "orig_size": os.path.getsize(src), "new_size": os.path.getsize(dst), "sha256": sha(dst), "patches": len(sp["patches"]),
           "entries_changed": diff, "entries_only_in_orig": sorted(set(A) - set(B)), "entries_only_in_new": sorted(set(B) - set(A)), "seconds": int(time.time() - t0)}
    if VERIFY:
        v = verify(dst, sp); row["verify"] = [(n, ok, d) for n, ok, d in v]; row["verified_all"] = all(ok for _, ok, _ in v)
        print("   verify:", "ALL OK" if row["verified_all"] else [x for x in v if not x[1]], flush=True)
    print(f"   {row['new_size']/1e6:.1f} MB, changed entries {diff}, {row['seconds']} s", flush=True)
    report.append(row)
rp = os.path.join(OUT, "build_report_verify.json" if VONLY else "build_report.json")
prev = json.load(open(rp, encoding="utf-8")) if os.path.exists(rp) else []
byp = {r.get("package"): r for r in prev}
for r in report: byp[r.get("package")] = r      # merge: a partial run only replaces the packages it touched
json.dump(list(byp.values()), open(rp, "w"), indent=1); report = list(byp.values())
print("\nbuild_report.json written;", sum(1 for r in report if "error" not in r), "built,", sum(1 for r in report if "error" in r), "failed")
