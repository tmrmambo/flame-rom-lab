#!/usr/bin/env python3
"""smali_find.py <cache_dir> <command> ...   (cache_dir = tmp\\dec_cache\\<apk>_<size>, created by ci\\decode_cache.py or patch_apk.py --cache)
  str   "<text>" [--max N]            smali files containing the text (const-string, field names, ...): finds the REAL class behind a jadx name
  cls   "<regex>"                     real class names whose smali path matches
  meth  "<class regex>" ["<method regex>"]   methods of matching classes: real name + descriptor + .locals + first instructions
  show  <real.class.Name> [method] [--max N] print the smali of a class or one method
  callers "<member ref text>" [--max N]       invoke/field sites mentioning e.g. "Lj1/c;->b(" (real names)
Real class names = smali path j1/b.smali -> j1.b. jadx names (p029j1.b, C3085a0, ...) are NOT the real ones.
"""
import os, re, sys

def smali_dirs(c): return [os.path.join(c, d) for d in sorted(os.listdir(c)) if d.startswith("smali")]
def walk(c):
    for sd in smali_dirs(c):
        for dp, dn, fn in os.walk(sd):
            for f in fn:
                if f.endswith(".smali"): yield sd, os.path.join(dp, f)
def real(sd, p): return os.path.relpath(p, sd).replace("\\", "/")[:-6].replace("/", ".")
def opt(name, default):
    return int(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default

def main():
    c, cmd = sys.argv[1], sys.argv[2]; mx = opt("--max", 40)
    if cmd == "str":
        needle = sys.argv[3]; n = 0
        for sd, p in walk(c):
            try: s = open(p, encoding="utf-8", errors="replace").read()
            except Exception: continue
            if needle in s:
                k = s.count(needle); print(f"{real(sd, p)}  x{k}  [{os.path.basename(sd)}]"); n += 1
                if n >= mx: print("... (max)"); break
    elif cmd == "cls":
        rg = re.compile(sys.argv[3]); n = 0
        for sd, p in walk(c):
            r = real(sd, p)
            if rg.search(r): print(f"{r}  [{os.path.basename(sd)}]"); n += 1
            if n >= mx: print("... (max)"); break
    elif cmd == "meth":
        crg = re.compile(sys.argv[3]); mrg = re.compile(sys.argv[4]) if len(sys.argv) > 4 and not sys.argv[4].startswith("--") else None; n = 0
        for sd, p in walk(c):
            r = real(sd, p)
            if not crg.search(r): continue
            L = open(p, encoding="utf-8", errors="replace").read().split("\n")
            print(f"== {r}  [{os.path.basename(sd)}]  {len(L)} lines")
            for i, l in enumerate(L):
                if l.startswith(".method") and (mrg is None or mrg.search(l)):
                    body = []; j = i + 1
                    while j < len(L) and not L[j].startswith(".end method"):
                        s = L[j].strip()
                        if s and not s.startswith((".", "#", ":")): body.append(s)
                        j += 1
                    print(f"   {l[8:]}   [{len(body)} instr]  " + " | ".join(body[:3])[:160]); n += 1
            if n >= mx * 4: print("... (max)"); break
    elif cmd == "show":
        name = sys.argv[3]; meth = sys.argv[4] if len(sys.argv) > 4 and not sys.argv[4].startswith("--") else None
        rel = name.replace(".", "/") + ".smali"
        for sd in smali_dirs(c):
            p = os.path.join(sd, *rel.split("/"))
            if os.path.exists(p):
                L = open(p, encoding="utf-8", errors="replace").read().split("\n"); out = []
                if meth is None: out = L
                else:
                    i = 0
                    while i < len(L):
                        if L[i].startswith(".method") and meth in L[i]:
                            j = i
                            while j < len(L) and not L[j].startswith(".end method"): j += 1
                            out += L[i:j + 1] + [""]; i = j
                        i += 1
                print(f"# {name} [{os.path.basename(sd)}] {len(out)} lines")
                print("\n".join(out[:opt('--max', 250)])); return
        print("class not found:", name)
    elif cmd == "callers":
        needle = sys.argv[3]; n = 0
        for sd, p in walk(c):
            try: L = open(p, encoding="utf-8", errors="replace").read().split("\n")
            except Exception: continue
            cur = None
            for i, l in enumerate(L):
                if l.startswith(".method"): cur = l[8:]
                elif needle in l and not l.startswith((".method", ".end")):
                    print(f"{real(sd, p)} :: {cur} :: {l.strip()[:150]}"); n += 1
                    if n >= mx: print("... (max)"); return
    else: print(__doc__)

if __name__ == "__main__": main()
