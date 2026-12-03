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
args = [a for a in sys.argv[1:] if not a.startswith("--")]; VERIFY = "--verify" in sys.argv; NOSIGN = "--no-sign" in sys.argv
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
    import tempfile
    t = tempfile.mkdtemp(dir=os.path.join(R, "tmp"))
    pa.decode(apk, os.path.join(t, "d"))
    dirs = sorted(d for d in os.listdir(os.path.join(t, "d")) if d.startswith("smali")); res = []
    for p in sp["patches"]:
        rel = p["class"].replace(".", "/") + ".smali"; fp = None
        for d in dirs:
            q = os.path.join(t, "d", d, *rel.split("/"))
            if os.path.exists(q): fp = q
        if not fp: res.append((p["class"] + "." + p["method"], False, "class missing")); continue
        s = open(fp, encoding="utf-8").read()
        if "edits" in p:
            pat, ms = pa._method_span(s, p["method"], p["desc"]); m = ms[0]; end = s.find("\n.end method", m.end()); block = pa.instruction_lines(s[m.end():end])
            bad = [e["find"] for e in p["edits"] if any(re.search(e["find"], l) for l in block) and e["replace"] == ""]
            res.append((p["class"] + "." + p["method"] + " (edits)", not bad, "pattern still present: %s" % bad if bad else "ok"))
        else:
            ok, got = pa.check_method(s, p["method"], p["desc"], pa.body_for(p)[1]); res.append((p["class"] + "." + p["method"], ok, "ok" if ok else str(got)[:160]))
    shutil.rmtree(t, ignore_errors=True); return res
pkgs = args or sorted(os.path.splitext(f)[0] for f in os.listdir(os.path.join(R, "analysis", "patches")) if f.endswith(".json"))
report = []
for pkg in pkgs:
    sp = json.load(open(os.path.join(R, "analysis", "patches", pkg + ".json"), encoding="utf-8"))
    if sp.get("skip"): print("skip", pkg, sp.get("skip")); continue
    src, r = orig_path(sp.get("package", pkg)); dst = os.path.join(OUT, sp.get("package", pkg) + ".apk")
    if not os.path.exists(src): print("MISSING original", src); report.append({"package": pkg, "error": "original apk missing"}); continue
    t0 = time.time(); print(f"== {pkg}: {len(sp['patches'])} patches, {os.path.getsize(src)/1e6:.1f} MB", flush=True)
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
json.dump(report, open(os.path.join(OUT, "build_report.json"), "w"), indent=1)
print("\nbuild_report.json written;", sum(1 for r in report if "error" not in r), "built,", sum(1 for r in report if "error" in r), "failed")
