import re, os
p = r"C:\Users\mujica\flame-lab\ci\sweep_scan.py"
s = open(p, encoding="utf-8").read()
# 1. skip list + partition-major ordering + flush + time budget
old_main_start = s.index("def main():")
new_main = '''def load_skip():
    sk = []
    f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "analysis", "sweep_skip.txt")
    if os.path.exists(f):
        for l in open(f, encoding="utf-8"):
            l = l.strip()
            if l and not l.startswith("#"): sk.append(l.rstrip("/") + "/")
    return sk

def rc_services():
    rows = []
    for dp, dn, fn in os.walk(ROOT):
        d = dp.replace("\\\\", "/") + "/"
        if "/etc/init/" not in d: continue
        for f in fn:
            if not f.endswith(".rc"): continue
            p = os.path.join(dp, f)
            try: lines = open(p, encoding="utf-8", errors="replace").read().split("\\n")
            except Exception: continue
            cur = None
            for l in lines:
                s = l.strip()
                if s.startswith("service "):
                    t = s.split()
                    cur = {"name": t[1] if len(t) > 1 else "", "exe": t[2] if len(t) > 2 else "", "args": " ".join(t[3:]), "file": os.path.relpath(p, ROOT).replace("\\\\", "/"), "user": "", "class": "", "flags": [], "seclabel": ""}
                    rows.append(cur)
                elif s.startswith(("on ", "import ")): cur = None
                elif cur is not None and s and not s.startswith("#"):
                    t = s.split()
                    if t[0] == "user": cur["user"] = t[1] if len(t) > 1 else ""
                    elif t[0] == "class": cur["class"] = " ".join(t[1:])
                    elif t[0] in ("disabled", "oneshot", "critical", "restart_period", "reboot_on_failure"): cur["flags"].append(t[0])
                    elif t[0] == "seclabel": cur["seclabel"] = t[1] if len(t) > 1 else ""
    with open(os.path.join(OUT, "rc_services.tsv"), "w", encoding="utf-8") as f:
        f.write("name\\texe\\targs\\tuser\\tclass\\tflags\\tseclabel\\tfile\\n")
        for r in rows: f.write("\\t".join([r["name"], r["exe"], r["args"], r["user"], r["class"], ",".join(r["flags"]), r["seclabel"], r["file"]]) + "\\n")
    print("rc services:", len(rows), flush=True)

def main():
    import time
    t0 = time.time(); BUDGET = float(os.environ.get("SWEEP_BUDGET_S", "5400"))
    rc_services()
    skip = load_skip(); skipped = 0
    files = []
    for dp, dn, fn in os.walk(ROOT):
        rel_dir = os.path.relpath(dp, ROOT).replace("\\\\", "/") + "/"
        if any(rel_dir.startswith(sk) for sk in skip):
            skipped += len(fn); dn[:] = []; continue
        for f in fn:
            if f.lower().endswith(SKIP_EXT): continue
            files.append(os.path.join(dp, f))
    # smallest-first inside each partition so a time-out still leaves most of the image covered
    files.sort(key=lambda p: (os.path.relpath(p, ROOT).split(os.sep)[0], os.path.getsize(p) if os.path.exists(p) else 0))
    print("files:", len(files), "skipped (google etc):", skipped, flush=True)
    kinds = collections.Counter(); nhits = 0
    ziplike = open(os.path.join(OUT, "ziplike.tsv"), "w", encoding="utf-8")
    elfs = open(os.path.join(OUT, "elf_list.tsv"), "w", encoding="utf-8")
    hitf = open(os.path.join(OUT, "sweep_hits.tsv"), "w", encoding="utf-8")
    hitf.write("path\\tmember\\tcategory\\tkeyword\\tcount\\tcontext\\n")
    done = 0
    with mp.Pool(4) as pool:
        for i, (path, res) in enumerate(pool.imap_unordered(process, files, chunksize=4)):
            done += 1; kinds[res["kind"]] += 1
            rel = os.path.relpath(path, ROOT).replace("\\\\", "/")
            if res["kind"] in ("zip", "dex"): ziplike.write(f"{rel}\\t{res['size']}\\t{res['kind']}\\t{res['members']}\\n")
            if res["kind"] == "elf": elfs.write(f"{rel}\\t{res['size']}\\n")
            for (m, cat, kw, cnt, ctx) in res["hits"]:
                hitf.write(f"{rel}\\t{m}\\t{cat}\\t{kw}\\t{cnt}\\t{ctx}\\n"); nhits += 1
            if i % 250 == 0:
                for fh in (ziplike, elfs, hitf): fh.flush()
                print(f"{i}/{len(files)} hits={nhits} elapsed={int(time.time()-t0)}s last={rel[-70:]}", flush=True)
            if time.time() - t0 > BUDGET:
                print("TIME BUDGET REACHED, stopping early at", done, "of", len(files), flush=True); pool.terminate(); break
    for fh in (ziplike, elfs, hitf): fh.close()
    print("kinds:", dict(kinds), "hits:", nhits, "scanned", done, "of", len(files), flush=True)

if __name__ == "__main__":
    main()
'''
s = s[:old_main_start] + new_main
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("rewritten main; file size", len(s))
