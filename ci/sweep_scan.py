#!/usr/bin/env python3
"""Routine sweep of a mounted firmware (/mnt/lab/<partition>):
 1. keyword scan (China anti-fraud / gov / real-name / CN SDK / carrier / remote-lock / silent-install) over
    dex, resources.arsc, binary manifests, small assets, native libs, ELF binaries and text files;
 2. every init service (rc files);
 3. every ELF in bin dirs;
 4. every zip-like / dex file with its path (to compare with the inventory: hidden apk / jar).
usage: sweep_scan.py <root> <outdir>
"""
import os, re, sys, zipfile, struct, multiprocessing as mp, collections, io

ROOT, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)

ZH = {
 "ANTIFRAUD_ZH": ["反诈", "国家反诈", "诈骗", "防诈", "伪基站", "骚扰电话", "涉诈", "公安", "警方", "报警"],
 "REALNAME_ZH": ["实名", "身份证", "未成年", "防沉迷", "青少年模式", "人脸核身"],
 "SECURITY_ZH": ["风险应用", "恶意软件", "病毒", "安全防护", "应用锁", "云控", "远程控制", "远程锁定", "远程擦除"],
}
EN = {
 "ANTIFRAUD_EN": r"anti[_\-]?fraud|fraud[_\-]?(call|sms|alert|warn)|scam[_\-]?(call|sms|alert)|fake[_\-]?(base[_\-]?station|cell)|pseudo[_\-]?base|bsm[_\-]?check|spam[_\-]?(call|sms)|harass",
 "GOV": r"\.gov\.cn|95110|12321|12377|cac\.gov|miit\.gov|npc\.gov|chinacourt|mps\.gov",
 "CN_SDK": r"com\.tencent\.(mm|mobileqq|tmsdk|bugly|beacon|smtt|tbs|qqpim|tmassistant)|com\.baidu\.|com\.alipay|com\.umeng|com\.igexin|cn\.jpush|cn\.jiguang|com\.qihoo|com\.sina\.|com\.bytedance\.|com\.ss\.android|com\.amap\.|com\.autonavi|com\.huawei\.hms|com\.heytap|com\.vivo\.|com\.mob\.|com\.iflytek|com\.unionpay|com\.cmic|cn\.com\.chinatelecom|com\.chinaunicom|cn\.gov",
 "CARRIER_CN": r"10086\.cn|189\.cn|10010\.com|chinamobile|chinatelecom|chinaunicom|cmpassport|wo\.com\.cn|e\.189",
 "REMOTE_LEVER": r"remote[_\-]?(lock|wipe|control|disable|install|uninstall)|kill[_\-]?switch|silent[_\-]?(install|uninstall)|install[_\-]?silent|device[_\-]?lock|devicelock|simlock|SimLock|force[_\-]?uninstall|remote[_\-]?config|cloud[_\-]?control|cloudcontrol|CloudControl",
 "UPLOAD_PII": r"upload[_\-]?(imei|oaid|contact|sms|location|applist|app[_\-]?list|packages?)|report[_\-]?(imei|oaid|app[_\-]?list|installed)|installed[_\-]?app[_\-]?(list|report)|getInstalledPackages.{0,40}(upload|report)",
}
def zh_variants(w):
    return [w.encode("utf-8"), w.encode("utf-16le")]
parts = []
catof = []
for cat, words in ZH.items():
    for w in words:
        for v in zh_variants(w):
            parts.append(re.escape(v)); catof.append((cat, w))
ZHRX = re.compile(b"|".join(parts))
ZHMAP = {}
for cat, words in ZH.items():
    for w in words:
        for v in zh_variants(w): ZHMAP[v] = (cat, w)
ENRX = {cat: re.compile(rx.encode()) for cat, rx in EN.items()}   # patterns are lower-case; blobs are lower-cased before matching (13x faster than re.I)
BIGEN = re.compile(b"|".join(b"(?:" + rx.encode() + b")" for rx in EN.values()))

SKIP_EXT = (".png", ".webp", ".jpg", ".jpeg", ".gif", ".ttf", ".otf", ".ogg", ".mp3", ".mp4", ".wav", ".pcm", ".bin_x", ".9.png", ".ico", ".mp4", ".webm", ".flac", ".aac", ".m4a", ".mov", ".avi", ".mkv", ".pb_skip")
SKIP_MEMBER = (".png", ".webp", ".jpg", ".jpeg", ".gif", ".ttf", ".otf", ".ogg", ".mp3", ".mp4", ".wav", ".webm", ".flac", ".m4a", ".mov", ".kotlin_builtins", ".kotlin_module", ".version", ".proto", ".arsc.flat", ".lottie", ".so_skip")
TEXT_EXT = (".xml", ".rc", ".json", ".conf", ".prop", ".txt", ".cfg", ".sh", ".policy", ".cil", ".ini", ".csv", ".yaml", ".yml", ".properties", ".list", ".config", ".dat_text")

def classify(bm):
    t = bm.lower()
    for cat, rx in ENRX.items():
        if rx.fullmatch(bm) or rx.search(bm): return cat, bm.decode("utf-8", "replace")[:60]
    return None, None

def scan_blob(blob, label, nonull=False):
    hits = {}
    zblob = blob; blob = blob.lower()
    def add(cat, kw, pos):
        k = (cat, kw)
        if k in hits: hits[k][0] += 1
        else:
            s = max(0, pos - 50)
            ctx = blob[s:pos + 90]
            ctx = ctx.replace(b"\x00", b"").decode("utf-8", "replace").replace("\n", " ").replace("\t", " ")
            hits[k] = [1, ctx[:140]]
    n = 0
    for m in ZHRX.finditer(zblob):
        n += 1
        if n > 4000: break
        cat, w = ZHMAP[m.group(0)]
        add(cat, w, m.start())
    n = 0
    for m in BIGEN.finditer(blob):
        n += 1
        if n > 4000: break
        cat, kw = classify(m.group(0))
        if cat: add(cat, kw.lower(), m.start())
    if nonull and b"\x00" in blob:
        nb = blob.replace(b"\x00", b"")
        if len(nb) < len(blob) * 0.9:
            n = 0
            for m in BIGEN.finditer(nb):
                n += 1
                if n > 2000: break
                cat, kw = classify(m.group(0))
                if not cat: continue
                k = (cat, kw.lower())
                if k in hits: hits[k][0] += 1
                else: hits[k] = [1, nb[max(0, m.start() - 40):m.start() + 80].decode("utf-8", "replace").replace("\n", " ").replace("\t", " ")[:140]]
    return hits

def process(path):
    res = {"hits": [], "kind": "", "size": 0, "members": 0}
    try:
        size = os.path.getsize(path); res["size"] = size
        if size == 0 or size > 600 * 1024 * 1024 or not os.path.isfile(path) or os.path.islink(path): return path, res
        low = path.lower()
        with open(path, "rb") as f: head = f.read(8)
        if head[:4] == b"PK\x03\x04":
            res["kind"] = "zip"
            try: z = zipfile.ZipFile(path)
            except Exception: return path, res
            for info in z.infolist():
                nm = info.filename; lnm = nm.lower()
                if lnm.endswith(SKIP_MEMBER) or info.file_size == 0 or info.file_size > 200 * 1024 * 1024: continue
                take = False; nonull = False
                if lnm.endswith(".dex"): take = True
                elif lnm.endswith("resources.arsc"): take = True; nonull = True
                elif lnm == "androidmanifest.xml": take = True; nonull = True
                elif lnm.startswith(("res/xml/", "res/raw/", "assets/")) and info.file_size < 4 * 1024 * 1024: take = True; nonull = True
                elif lnm.endswith(".so") and info.file_size < 80 * 1024 * 1024: take = True
                elif lnm.endswith((".json", ".xml", ".txt", ".properties", ".conf", ".cfg")) and info.file_size < 4 * 1024 * 1024: take = True
                if not take: continue
                try: data = z.read(info)
                except Exception: continue
                res["members"] += 1
                for (cat, kw), (cnt, ctx) in scan_blob(data, nm, nonull).items():
                    res["hits"].append((nm, cat, kw, cnt, ctx))
        elif head[:4] == b"\x7fELF":
            res["kind"] = "elf"
            with open(path, "rb") as f: data = f.read()
            for (cat, kw), (cnt, ctx) in scan_blob(data, "", False).items():
                res["hits"].append(("", cat, kw, cnt, ctx))
        elif head[:3] == b"dex":
            res["kind"] = "dex"
            with open(path, "rb") as f: data = f.read()
            for (cat, kw), (cnt, ctx) in scan_blob(data, "", False).items():
                res["hits"].append(("", cat, kw, cnt, ctx))
        elif low.endswith(TEXT_EXT) and size < 30 * 1024 * 1024:
            res["kind"] = "text"
            with open(path, "rb") as f: data = f.read()
            for (cat, kw), (cnt, ctx) in scan_blob(data, "", True).items():
                res["hits"].append(("", cat, kw, cnt, ctx))
    except Exception as e:
        res["kind"] = "err:" + type(e).__name__
    return path, res

def load_skip():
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
        d = dp.replace("\\", "/") + "/"
        if "/etc/init/" not in d: continue
        for f in fn:
            if not f.endswith(".rc"): continue
            p = os.path.join(dp, f)
            try: lines = open(p, encoding="utf-8", errors="replace").read().split("\n")
            except Exception: continue
            cur = None
            for l in lines:
                s = l.strip()
                if s.startswith("service "):
                    t = s.split()
                    cur = {"name": t[1] if len(t) > 1 else "", "exe": t[2] if len(t) > 2 else "", "args": " ".join(t[3:]), "file": os.path.relpath(p, ROOT).replace("\\", "/"), "user": "", "class": "", "flags": [], "seclabel": ""}
                    rows.append(cur)
                elif s.startswith(("on ", "import ")): cur = None
                elif cur is not None and s and not s.startswith("#"):
                    t = s.split()
                    if t[0] == "user": cur["user"] = t[1] if len(t) > 1 else ""
                    elif t[0] == "class": cur["class"] = " ".join(t[1:])
                    elif t[0] in ("disabled", "oneshot", "critical", "restart_period", "reboot_on_failure"): cur["flags"].append(t[0])
                    elif t[0] == "seclabel": cur["seclabel"] = t[1] if len(t) > 1 else ""
    with open(os.path.join(OUT, "rc_services.tsv"), "w", encoding="utf-8") as f:
        f.write("name\texe\targs\tuser\tclass\tflags\tseclabel\tfile\n")
        for r in rows: f.write("\t".join([r["name"], r["exe"], r["args"], r["user"], r["class"], ",".join(r["flags"]), r["seclabel"], r["file"]]) + "\n")
    print("rc services:", len(rows), flush=True)

def main():
    import time
    t0 = time.time(); BUDGET = float(os.environ.get("SWEEP_BUDGET_S", "5400"))
    rc_services()
    skip = load_skip(); skipped = 0
    files = []
    for dp, dn, fn in os.walk(ROOT):
        rel_dir = os.path.relpath(dp, ROOT).replace("\\", "/") + "/"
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
    hitf.write("path\tmember\tcategory\tkeyword\tcount\tcontext\n")
    done = 0
    with mp.Pool(4) as pool:
        for i, (path, res) in enumerate(pool.imap_unordered(process, files, chunksize=4)):
            done += 1; kinds[res["kind"]] += 1
            rel = os.path.relpath(path, ROOT).replace("\\", "/")
            if res["kind"] in ("zip", "dex"): ziplike.write(f"{rel}\t{res['size']}\t{res['kind']}\t{res['members']}\n")
            if res["kind"] == "elf": elfs.write(f"{rel}\t{res['size']}\n")
            for (m, cat, kw, cnt, ctx) in res["hits"]:
                hitf.write(f"{rel}\t{m}\t{cat}\t{kw}\t{cnt}\t{ctx}\n"); nhits += 1
            if i % 250 == 0:
                for fh in (ziplike, elfs, hitf): fh.flush()
                print(f"{i}/{len(files)} hits={nhits} elapsed={int(time.time()-t0)}s last={rel[-70:]}", flush=True)
            if time.time() - t0 > BUDGET:
                print("TIME BUDGET REACHED, stopping early at", done, "of", len(files), flush=True); pool.terminate(); break
    for fh in (ziplike, elfs, hitf): fh.close()
    print("kinds:", dict(kinds), "hits:", nhits, "scanned", done, "of", len(files), flush=True)

if __name__ == "__main__":
    main()
