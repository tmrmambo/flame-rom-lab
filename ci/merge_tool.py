import os, re, shutil
R = r"C:\Users\mujica\flame-lab"
src = open(os.path.join(R, "reports", "P3", "patch_apk_p3.py"), encoding="utf-8").read()
shutil.copyfile(os.path.join(R, "ci", "patch_apk.py"), os.path.join(R, "tmp", "patch_apk.before_merge.py"))
a = src.index("def find_class_file(")
b = src.index("def run(")
new_fn = '''_CLS_INDEX = {}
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

'''
out = src[:a] + new_fn + src[b:]
# keep the --cache / --match-size etc. exactly as in P3's copy (it was derived from ci/patch_apk.py); header doc: add the note
out = out.replace('Class names are the REAL ones (smali path j1/b.smali -> "j1.b"), NOT the jadx names (jadx renames p029j1, C3085a0 ...).',
                  'Class names are the REAL ones (smali path j1/b.smali -> "j1.b"), NOT the jadx names (jadx renames p029j1, C3085a0 ...).\nClasses are located by their ".class" line (case-exact), because Windows paths are case-insensitive and apktool renames colliding files to x.1 / x.1.smali.\nPATCH B "find" may contain a real newline: it then matches TWO consecutive instruction lines (only .line / blank lines may sit between) and both are replaced.')
open(os.path.join(R, "ci", "patch_apk.py"), "w", encoding="utf-8", newline="\n").write(out)
import ast; ast.parse(out); print("merged ci/patch_apk.py", len(out), "bytes; syntax ok; previous version saved to tmp/patch_apk.before_merge.py")
print("uses find_class_file at:", [i + 1 for i, l in enumerate(out.split("\n")) if "find_class_file(" in l])
