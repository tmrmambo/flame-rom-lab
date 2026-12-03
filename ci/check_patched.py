import zipfile, subprocess, os, re, shutil, tempfile, json, importlib.util
R = r"C:\Users\mujica\flame-lab"
spec = importlib.util.spec_from_file_location("pa", os.path.join(R, "ci", "patch_apk.py")); pa = importlib.util.module_from_spec(spec); spec.loader.exec_module(pa)
OUT = os.path.join(R, "out", "HTMLViewer_patched.apk")
a = zipfile.ZipFile(os.path.join(R, "apks_out", "apk", "system", "system", "priv-app", "HTMLViewer", "HTMLViewer.apk")); b = zipfile.ZipFile(OUT)
A = {i.filename: i for i in a.infolist()}; B = {i.filename: i for i in b.infolist()}
print("entries original/patched:", len(A), len(B), "| only in original:", sorted(set(A) - set(B)), "| only in patched:", sorted(set(B) - set(A)))
diff = [n for n in A if n in B and (A[n].CRC != B[n].CRC or A[n].compress_type != B[n].compress_type)]
print("entries that differ:", diff, "| all other entries byte-identical (CRC + method):", len(A) - len(diff) - 3)
t = tempfile.mkdtemp(dir=os.path.join(R, "tmp"))
r = subprocess.run([pa.JAVA, "-jar", pa.APKTOOL, "d", "-r", "-f", "-o", os.path.join(t, "d"), OUT], capture_output=True, text=True); print("decode final apk rc", r.returncode)
spec_j = json.load(open(os.path.join(R, "analysis", "patches", "htmlviewer.json"), encoding="utf-8"))
allok = True
for p in spec_j["patches"]:
    rel = p["class"].replace(".", "/") + ".smali"; fp = None
    for d in sorted(os.listdir(os.path.join(t, "d"))):
        q = os.path.join(t, "d", d, *rel.split("/"))
        if d.startswith("smali") and os.path.exists(q): fp = q
    s = open(fp, encoding="utf-8").read()
    # after the dex round trip baksmali may rename registers (p0 for locals 0); compare against the semantic body
    m = re.search(r"^\.method [^\n]*? " + re.escape(p["method"]) + re.escape(p["desc"]) + r"\s*$", s, re.M); end = s.find("\n.end method", m.end())
    got = pa.instruction_lines(s[m.end():end])
    exp = pa.body_for(p)[1]
    ok = got == exp; allok &= ok
    print(("OK   " if ok else "FAIL ") + p["class"].split(".")[-1] + "." + p["method"], "->", got)
print("ALL SIX METHODS CONTAIN ONLY THE PATCH BODY:", allok)
# collateral: other methods of the same classes untouched? count methods in Utils before/after
shutil.rmtree(t, ignore_errors=True)
