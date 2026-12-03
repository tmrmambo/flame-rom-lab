#!/usr/bin/env python3
"""patch_apk.py <in.apk> <spec.json> <out.apk> [--keep-work] [--match-size N] [--cache] [--no-sign]
Dex-only patching: apktool decodes the smali (no resources), the named methods get a new body / line edits, the changed dex files are
rebuilt and ONLY those classesN.dex entries are swapped into the ORIGINAL zip (everything else byte-identical, same compression).
Then META-INF signatures are dropped, zipalign -p, apksigner v2+v3 with the local key (keys/flame_key.pk8 + flame_cert.pem).

--cache    decode the APK once into tmp/dec_cache/<apk>_<size>/ (read-only reference for grepping smali) and copy it per run.
--no-sign  stop after the rebuild + dex swap (checks that the smali assembles), writes <out.apk> unsigned.

Spec: {"package": "...", "patches": [ PATCH, ... ]}
PATCH A (replace the whole method body):
  {"class": "a.b.C", "method": "name", "desc": "(Landroid/content/Context;)V", "body": BODY}
  BODY = "return-void" | "return-null" | "return-false" | "return-true" | "return-zero-wide" | "return-empty-string"
         | "enum:Lcls$E;->NAME" | "raw"   (raw needs "locals": N and "lines": ["smali line", ...])
PATCH B (edit instruction lines inside a method, everything else stays):
  {"class": "...", "method": "...", "desc": "...", "edits": [{"find": "<regex matched against the stripped instruction line>", "replace": "<new line, \\n for several, '' deletes>", "expect": 1}]}
Class names are the REAL ones (smali path j1/b.smali -> "j1.b"), NOT the jadx names (jadx renames p029j1, C3085a0 ...).
Classes are located by their ".class" line (case-exact), because Windows paths are case-insensitive and apktool renames colliding files to x.1 / x.1.smali.
PATCH B "find" may contain a real newline: it then matches TWO consecutive instruction lines (only .line / blank lines may sit between) and both are replaced.
"""
import os, sys, re, json, shutil, subprocess, zipfile, tempfile
R = r"C:\Users\mujica\flame-lab"
JAVA = os.path.join(R, "tools", "jre17", "bin", "java.exe")
APKTOOL = os.path.join(R, "tools", "apktool", "apktool.jar")
BT = os.path.join(R, "tools", "build-tools")
KEY = os.path.join(R, "keys", "flame_key.pk8"); CERT = os.path.join(R, "keys", "flame_cert.pem")

BODIES = {
    "return-void": (0, ["return-void"]),
    "return-null": (1, ["const/4 v0, 0x0", "return-object v0"]),
    "return-false": (1, ["const/4 v0, 0x0", "return v0"]),
    "return-true": (1, ["const/4 v0, 0x1", "return v0"]),
    "return-zero-wide": (2, ["const-wide/16 v0, 0x0", "return-wide v0"]),
    "return-empty-string": (1, ['const-string v0, ""', "return-object v0"]),
}

def body_for(spec):
    b = spec["body"]
    if b in BODIES: return BODIES[b]
    if b.startswith("enum:"):
        cls, name = b[5:].split(";->"); cls += ";"
        return 1, [f"sget-object v0, {cls}->{name}:{cls}", "return-object v0"]
    if b == "raw": return int(spec["locals"]), [l.strip() for l in spec["lines"]]
    raise SystemExit("unknown body " + b)

def _method_span(text, name, desc):
    pat = re.compile(r"^\.method (?:(?P<mods>[^\n]*?) )?" + re.escape(name) + re.escape(desc) + r"\s*$", re.M)
    return pat, list(pat.finditer(text))

def replace_method(text, name, desc, body, spec=None):
    """returns (new_text, count). Keeps the .method line, annotations and .param blocks, drops registers + code."""
    locals_n, lines = body_for(spec if spec else {"body": body})
    pat, ms = _method_span(text, name, desc)
    out = []; pos = 0; n = 0
    for m in ms:
        end = text.find("\n.end method", m.end())
        if end < 0: raise SystemExit("no .end method for " + name)
        block = text[m.end():end]
        if "abstract" in (m.group("mods") or "") or "native" in (m.group("mods") or ""): raise SystemExit("abstract/native " + name)
        keep = []; lines_in = block.split("\n"); idx = 0
        def skip_blank(k):
            while k < len(lines_in) and not lines_in[k].strip(): k += 1
            return k
        while idx < len(lines_in):
            ln = lines_in[idx]; s = ln.strip()
            if s.startswith(".annotation"):
                while idx < len(lines_in):
                    keep.append(lines_in[idx])
                    if lines_in[idx].strip().startswith(".end annotation"): break
                    idx += 1
            elif s.startswith(".param"):
                keep.append(ln)
                nxt = skip_blank(idx + 1)
                while nxt < len(lines_in) and lines_in[nxt].strip().startswith(".annotation"):
                    while nxt < len(lines_in) and not lines_in[nxt].strip().startswith(".end annotation"): nxt += 1
                    nxt = skip_blank(nxt + 1)
                if nxt < len(lines_in) and lines_in[nxt].strip().startswith(".end param") and nxt > idx + 1:
                    idx += 1
                    while idx <= nxt:
                        keep.append(lines_in[idx]); idx += 1
                    idx = nxt
            idx += 1
        new = "\n    .locals %d\n" % locals_n + "\n".join(x for x in keep if x.strip()) + ("\n" if keep else "") + "\n".join("    " + l for l in lines) + "\n"
        out.append(text[pos:m.end()]); out.append(new); pos = end + 1
        n += 1
    out.append(text[pos:])
    return "".join(out), n

def edit_method(text, name, desc, edits):
    """line edits inside ONE method. returns (new_text, count_of_methods, per-edit applied counts).
    An edit whose "find" contains a real newline matches TWO consecutive instruction lines (regex per line, only .line / blank lines may sit between); both are replaced by "replace"."""
    pat, ms = _method_span(text, name, desc)
    if len(ms) != 1: return text, len(ms), []
    m = ms[0]; end = text.find("\n.end method", m.end()); block = text[m.end():end].split("\n")
    applied = [0] * len(edits)
    def is_ins(l):
        s = l.strip(); return bool(s) and not s.startswith((".", "#", ":"))
    def indent(ln): return ln[:len(ln) - len(ln.lstrip())]
    drop = set(); repl = {}
    for k, e in enumerate(edits):
        if "\n" not in e["find"]: continue
        r1, r2 = e["find"].split("\n", 1)
        for i, ln in enumerate(block):
            if i in drop or i in repl or not is_ins(ln) or not re.search(r1, ln.strip()): continue
            j = i + 1
            while j < len(block) and (not block[j].strip() or block[j].strip().startswith(".line")): j += 1
            if j < len(block) and is_ins(block[j]) and re.search(r2, block[j].strip()):
                repl[i] = [indent(ln) + x.strip() for x in e["replace"].split("\n")] if e["replace"] != "" else []
                drop.add(j); applied[k] += 1
    res = []
    for i, ln in enumerate(block):
        if i in drop: continue
        if i in repl: res.extend(repl[i]); continue
        s = ln.strip(); done = False
        if is_ins(ln):
            for k, e in enumerate(edits):
                if "\n" in e["find"]: continue
                if re.search(e["find"], s):
                    applied[k] += 1; done = True
                    if e["replace"] != "":
                        for rl in e["replace"].split("\n"): res.append(indent(ln) + rl.strip())
                    break
        if not done: res.append(ln)
    return text[:m.end()] + "\n".join(res) + text[end:], 1, applied

def instruction_lines(method_block):
    """instruction lines of a smali method body (no directives, no comments, no labels, no annotation bodies)"""
    res = []; in_ann = False
    for l in method_block.split("\n"):
        s = l.strip()
        if s.startswith(".annotation"): in_ann = True; continue
        if s.startswith(".end annotation"): in_ann = False; continue
        if in_ann or not s or s.startswith((".", "#", ":")): continue
        res.append(s)
    return res

def check_method(text, name, desc, expected_lines):
    pat, ms = _method_span(text, name, desc)
    m = ms[0]; end = text.find("\n.end method", m.end())
    got = instruction_lines(text[m.end():end])
    exp = [l for l in expected_lines if l and not l.startswith((".", "#", ":"))]
    return got == exp, got

_CLS_INDEX = {}
def _cls_line(fp):
    try:
        with open(fp, encoding="utf-8", errors="replace") as f:
            for _ in range(4):
                ln = f.readline()
                if ln.startswith(".class"): return ln.split()[-1]
    except OSError:
        pass
    return None

def find_class_file(dec, smali_dirs, cls):
    """Case-exact lookup of the smali file of a REAL class name. Windows paths are case-insensitive, so r6/b.smali also opens R6/b.smali, and
    apktool then stores one of two colliding names as 'r6.1' / 'b.1.smali'. The only reliable key is the '.class L<name>;' line inside the file:
    1) direct path (verified against the .class line), 2) the '.1' collision variants, 3) a one-off index of every smali file of the decode."""
    want = "L" + cls.replace(".", "/") + ";"
    parts = cls.split(".")
    for d in smali_dirs:
        cands = [os.path.join(dec, d)]
        for comp in parts[:-1]:
            cands = [os.path.join(c, v) for c in cands for v in (comp, comp + ".1") if os.path.isdir(os.path.join(c, v))]
        for c in cands:
            for v in (parts[-1] + ".smali", parts[-1] + ".1.smali"):
                fp = os.path.join(c, v)
                if os.path.isfile(fp) and _cls_line(fp) == want: return (d, fp)
    key = os.path.abspath(dec)
    if key not in _CLS_INDEX:
        idx = {}
        for d in smali_dirs:
            for dp, dn, fn in os.walk(os.path.join(dec, d)):
                for f in fn:
                    if f.endswith(".smali"):
                        fp = os.path.join(dp, f); c = _cls_line(fp)
                        if c: idx.setdefault(c, []).append((d, fp))
        _CLS_INDEX[key] = idx
    hits = _CLS_INDEX[key].get(want, [])
    if len(hits) > 1: raise SystemExit("class defined twice: " + cls + " " + str(hits))
    return hits[0] if hits else None

def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print("COMMAND FAILED:", " ".join(cmd)[:200]); print(r.stdout[-1500:]); print(r.stderr[-1500:]); sys.exit(1)
    return r.stdout + r.stderr

def decode(apk_in, dec):
    run([JAVA, "-jar", APKTOOL, "d", "-r", "-f", "-o", dec, apk_in])

def cache_dir(apk_in):
    return os.path.join(R, "tmp", "dec_cache", os.path.splitext(os.path.basename(apk_in))[0] + "_%d" % os.path.getsize(apk_in))

def main():
    apk_in, spec_f, apk_out = sys.argv[1:4]; keep = "--keep-work" in sys.argv; use_cache = "--cache" in sys.argv; nosign = "--no-sign" in sys.argv
    spec = json.load(open(spec_f, encoding="utf-8"))
    os.makedirs(os.path.join(R, "tmp"), exist_ok=True)
    work = tempfile.mkdtemp(prefix="patch_", dir=os.path.join(R, "tmp"))
    dec = os.path.join(work, "dec")
    if use_cache:
        cd = cache_dir(apk_in)
        if not os.path.exists(os.path.join(cd, "apktool.yml")):
            print("decode (smali only) into cache", cd, "...", flush=True); decode(apk_in, cd)
        print("copy cache ...", flush=True); shutil.copytree(cd, dec)
    else:
        print("decode (smali only) ...", flush=True); decode(apk_in, dec)
    smali_dirs = sorted(d for d in os.listdir(dec) if d.startswith("smali"))
    changed_dirs = set(); applied = []
    for p in spec["patches"]:
        found = find_class_file(dec, smali_dirs, p["class"])
        if not found: raise SystemExit("class not found: " + p["class"] + "  (use the REAL class name, not the jadx one)")
        d, fp = found
        t = open(fp, encoding="utf-8").read()
        if "edits" in p:
            t2, n, cnt = edit_method(t, p["method"], p["desc"], p["edits"])
            if n != 1: raise SystemExit(f"{p['class']}.{p['method']}{p['desc']}: matched {n} methods (expected 1)")
            for k, e in enumerate(p["edits"]):
                if cnt[k] != e.get("expect", 1): raise SystemExit(f"{p['class']}.{p['method']}: edit {k} {e['find']!r} applied {cnt[k]}x, expected {e.get('expect', 1)}")
            applied.append(f"{d}: {p['class']}.{p['method']}{p['desc']} -> {len(p['edits'])} line edit(s) {cnt}")
        else:
            t2, n = replace_method(t, p["method"], p["desc"], p["body"], p)
            if n != 1: raise SystemExit(f"{p['class']}.{p['method']}{p['desc']}: matched {n} methods (expected 1)")
            okc, got = check_method(t2, p["method"], p["desc"], body_for(p)[1])
            if not okc: raise SystemExit(f"{p['class']}.{p['method']}: body check FAILED, instructions left: {got}")
            applied.append(f"{d}: {p['class']}.{p['method']}{p['desc']} -> {p['body']}")
        open(fp, "w", encoding="utf-8", newline="\n").write(t2)
        changed_dirs.add(d)
    for a in applied: print("  patched", a)
    dexmap = {d: ("classes.dex" if d == "smali" else d.replace("smali_", "") + ".dex") for d in changed_dirs}
    print("rebuild ...", flush=True)
    rebuilt = os.path.join(work, "rebuilt.apk")
    run([JAVA, "-jar", APKTOOL, "b", dec, "-o", rebuilt])
    zr = zipfile.ZipFile(rebuilt); newdex = {}
    for d, dexname in dexmap.items():
        if dexname not in zr.namelist(): raise SystemExit("rebuilt apk lacks " + dexname + " " + str(zr.namelist()[:10]))
        newdex[dexname] = zr.read(dexname)
    zi = zipfile.ZipFile(apk_in)
    target = int(sys.argv[sys.argv.index("--match-size") + 1]) if "--match-size" in sys.argv else None
    PADNAME = "META-INF/flame_pad.bin"
    def build(pad):
        unsigned = os.path.join(work, "unsigned.apk")
        with zipfile.ZipFile(unsigned, "w") as zo:
            for info in zi.infolist():
                nm = info.filename
                if nm.startswith("META-INF/") and re.search(r"\.(SF|RSA|DSA|EC)$|MANIFEST\.MF$", nm): continue
                data = newdex.get(nm, None)
                if data is None: data = zi.read(info)
                ni = zipfile.ZipInfo(nm, date_time=info.date_time); ni.compress_type = info.compress_type; ni.external_attr = info.external_attr
                zo.writestr(ni, data)
            if pad > 0:
                pi = zipfile.ZipInfo(PADNAME, date_time=(2009, 1, 1, 0, 0, 0)); pi.compress_type = zipfile.ZIP_STORED
                zo.writestr(pi, bytes(pad))
        if nosign:
            shutil.copyfile(unsigned, apk_out); return os.path.getsize(apk_out)
        aligned = os.path.join(work, "aligned.apk")
        if os.path.exists(aligned): os.remove(aligned)
        run([os.path.join(BT, "zipalign.exe"), "-p", "-f", "4", unsigned, aligned])
        if os.path.exists(apk_out): os.remove(apk_out)
        run([JAVA, "-jar", os.path.join(BT, "lib", "apksigner.jar"), "sign", "--key", KEY, "--cert", CERT, "--v1-signing-enabled", "false",
             "--v2-signing-enabled", "true", "--v3-signing-enabled", "true", "--out", apk_out, aligned])
        return os.path.getsize(apk_out)
    print("original entries:", len(zi.infolist()), "| replaced dex:", sorted(newdex), flush=True)
    size = build(0); print("output size without filler:", size, flush=True)
    if target is not None:
        if size > target: raise SystemExit(f"patched APK ({size}) is larger than the target size ({target})")
        pad = target - size - (30 + len(PADNAME) + 46 + len(PADNAME))
        for it in range(8):
            if pad < 1: raise SystemExit("filler would be empty")
            size = build(pad); print(f"  exact-size pass {it}: filler {pad} -> {size} (target {target})", flush=True)
            if size == target: break
            pad += target - size
        if size != target: raise SystemExit("could not reach the exact size")
    if not nosign:
        v = run([JAVA, "-jar", os.path.join(BT, "lib", "apksigner.jar"), "verify", "--min-sdk-version", "28", "--print-certs", "-v", apk_out])
        print("\n".join(l for l in v.split("\n") if re.search(r"Verifies|v3 scheme|SHA-256|Number of signers|WARNING|ERROR", l))[:700])
    print("OUT", apk_out, os.path.getsize(apk_out))
    if not keep: shutil.rmtree(work, ignore_errors=True)
    else: print("work dir:", work)

if __name__ == "__main__":
    main()
