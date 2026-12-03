#!/usr/bin/env python3
"""patch_apk.py <in.apk> <spec.json> <out.apk> [--keep-work]
Dex-only patching: apktool decodes the smali (no resources), the named methods get a new body, the changed dex files are
rebuilt, and ONLY those classesN.dex entries are swapped into the ORIGINAL zip (everything else byte-identical, same compression).
Then META-INF signatures are dropped, zipalign -p, apksigner v2+v3 with the local key (keys/flame_key.pk8 + flame_cert.pem).
Spec: {"package": "...", "patches": [{"class": "a.b.C", "method": "name", "desc": "(Landroid/content/Context;)V", "body": "return-void"|"return-null"|"return-false"|"return-true"|"enum:Lcls;->NAME"}]}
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
}

def body_for(spec):
    b = spec["body"]
    if b in BODIES: return BODIES[b]
    if b.startswith("enum:"):  # enum:Lpkg/Cls$E;->NAME  (field type == enum class)
        cls, name = b[5:].split(";->")
        cls += ";"
        return 1, [f"sget-object v0, {cls}->{name}:{cls}", "return-object v0"]
    raise SystemExit("unknown body " + b)

def replace_method(text, name, desc, body):
    """returns (new_text, count). Keeps the .method line, annotations and .param blocks, drops code."""
    locals_n, lines = body_for({"body": body})
    pat = re.compile(r"^\.method (?P<mods>[^\n]*?) " + re.escape(name) + re.escape(desc) + r"\s*$", re.M)
    out = []; pos = 0; n = 0
    for m in pat.finditer(text):
        end = text.find("\n.end method", m.end())
        if end < 0: raise SystemExit("no .end method for " + name)
        block = text[m.end():end]
        if "abstract" in m.group("mods") or "native" in m.group("mods"): raise SystemExit("abstract/native " + name)
        keep = []; lines_in = block.split("\n"); idx = 0
        while idx < len(lines_in):
            ln = lines_in[idx]; s = ln.strip()
            if s.startswith(".annotation"):            # method-level annotation block
                while idx < len(lines_in):
                    keep.append(lines_in[idx])
                    if lines_in[idx].strip().startswith(".end annotation"): break
                    idx += 1
            elif s.startswith(".param"):               # single-line .param, or block form ending with .end param
                keep.append(ln)
                nxt = idx + 1
                def skip_blank(k):
                    while k < len(lines_in) and not lines_in[k].strip(): k += 1
                    return k
                nxt = skip_blank(nxt)
                while nxt < len(lines_in) and lines_in[nxt].strip().startswith(".annotation"):   # walk nested annotation blocks only
                    while nxt < len(lines_in) and not lines_in[nxt].strip().startswith(".end annotation"): nxt += 1
                    nxt = skip_blank(nxt + 1)
                if nxt < len(lines_in) and lines_in[nxt].strip().startswith(".end param") and nxt > idx + 1:
                    idx += 1                            # block form: keep everything up to .end param
                    while idx <= nxt:
                        keep.append(lines_in[idx]); idx += 1
                    idx = nxt
            idx += 1
        new = "\n    .locals %d\n" % locals_n + "\n".join(x for x in keep if x.strip()) + ("\n" if keep else "") + "\n".join("    " + l for l in lines) + "\n"
        out.append(text[pos:m.end()]); out.append(new); pos = end + 1
        n += 1
    out.append(text[pos:])
    return "".join(out), n

def instruction_lines(method_block):
    """instruction lines of a smali method body (no directives, no comments, no labels)"""
    res = []; in_ann = False
    for l in method_block.split("\n"):
        s = l.strip()
        if s.startswith(".annotation"): in_ann = True; continue
        if s.startswith(".end annotation"): in_ann = False; continue
        if in_ann or not s or s.startswith((".", "#", ":")): continue
        res.append(s)
    return res

def check_method(text, name, desc, expected_lines):
    m = re.search(r"^\.method [^\n]*? " + re.escape(name) + re.escape(desc) + r"\s*$", text, re.M)
    end = text.find("\n.end method", m.end())
    got = instruction_lines(text[m.end():end])
    return got == expected_lines, got

def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print("COMMAND FAILED:", " ".join(cmd)[:200]); print(r.stdout[-1500:]); print(r.stderr[-1500:]); sys.exit(1)
    return r.stdout + r.stderr

def main():
    apk_in, spec_f, apk_out = sys.argv[1:4]; keep = "--keep-work" in sys.argv
    spec = json.load(open(spec_f, encoding="utf-8"))
    work = tempfile.mkdtemp(prefix="patch_", dir=os.path.join(R, "tmp") if os.path.isdir(os.path.join(R, "tmp")) else None)
    dec = os.path.join(work, "dec")
    print("decode (smali only) ...", flush=True)
    run([JAVA, "-jar", APKTOOL, "d", "-r", "-f", "-o", dec, apk_in])
    smali_dirs = sorted(d for d in os.listdir(dec) if d.startswith("smali"))
    changed_dirs = set(); applied = []
    for p in spec["patches"]:
        rel = p["class"].replace(".", "/") + ".smali"
        found = None
        for d in smali_dirs:
            fp = os.path.join(dec, d, *rel.split("/"))
            if os.path.exists(fp): found = (d, fp); break
        if not found: raise SystemExit("class not found: " + p["class"])
        d, fp = found
        t = open(fp, encoding="utf-8").read()
        t2, n = replace_method(t, p["method"], p["desc"], p["body"])
        if n != 1: raise SystemExit(f"{p['class']}.{p['method']}{p['desc']}: matched {n} methods (expected 1)")
        okc, got = check_method(t2, p["method"], p["desc"], body_for(p)[1])
        if not okc: raise SystemExit(f"{p['class']}.{p['method']}: body check FAILED, instructions left: {got}")
        open(fp, "w", encoding="utf-8", newline="\n").write(t2)
        changed_dirs.add(d); applied.append(f"{d}: {p['class']}.{p['method']}{p['desc']} -> {p['body']}")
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
    target = None
    if "--match-size" in sys.argv: target = int(sys.argv[sys.argv.index("--match-size") + 1])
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
            if pad > 0:   # last entry: zero filler so the signed file has exactly the original byte size
                pi = zipfile.ZipInfo(PADNAME, date_time=(2009, 1, 1, 0, 0, 0)); pi.compress_type = zipfile.ZIP_STORED
                zo.writestr(pi, bytes(pad))
        aligned = os.path.join(work, "aligned.apk")
        if os.path.exists(aligned): os.remove(aligned)
        run([os.path.join(BT, "zipalign.exe"), "-p", "-f", "4", unsigned, aligned])
        if os.path.exists(apk_out): os.remove(apk_out)
        run([JAVA, "-jar", os.path.join(BT, "lib", "apksigner.jar"), "sign", "--key", KEY, "--cert", CERT, "--v1-signing-enabled", "false",
             "--v2-signing-enabled", "true", "--v3-signing-enabled", "true", "--out", apk_out, aligned])
        return os.path.getsize(apk_out)

    print("original entries:", len(zi.infolist()), "| replaced dex:", sorted(newdex), flush=True)
    size = build(0)
    print("signed size without filler:", size, flush=True)
    if target is not None:
        if size > target: raise SystemExit(f"patched APK ({size}) is larger than the target size ({target})")
        pad = target - size - (30 + len(PADNAME) + 46 + len(PADNAME))
        for it in range(8):
            if pad < 1: raise SystemExit("filler would be empty")
            size = build(pad); print(f"  exact-size pass {it}: filler {pad} -> {size} (target {target})", flush=True)
            if size == target: break
            pad += target - size
        if size != target: raise SystemExit("could not reach the exact size")
    v = run([JAVA, "-jar", os.path.join(BT, "lib", "apksigner.jar"), "verify", "--print-certs", "-v", apk_out])
    print("\n".join(l for l in v.split("\n") if re.search(r"Verifies|v[123]|SHA-256|Number of signers|WARNING|ERROR", l))[:900])
    print("OUT", apk_out, os.path.getsize(apk_out))
    if not keep: shutil.rmtree(work, ignore_errors=True)
    else: print("work dir:", work)

if __name__ == "__main__":
    main()
