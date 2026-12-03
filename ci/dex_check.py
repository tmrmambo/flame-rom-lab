import os, sys, json, struct, zipfile, csv, zlib
csv.field_size_limit(10**8)
R = r"C:\Users\mujica\flame-lab"
rep = json.load(open(os.path.join(R, "out", "build", "build_report.json"), encoding="utf-8")) if os.path.exists(os.path.join(R, "out", "build", "build_report.json")) else None
inv = {}
for r in csv.DictReader(open(os.path.join(R, "bundle", "meta", "inventory.csv"), encoding="utf-8")):
    if r["package"] and r["package"] not in inv: inv[r["package"]] = r
def hdr(b):
    # dex header: magic(8) checksum(4) sha1(20) file_size(4) header_size(4) endian(4) link_size(4) link_off(4) map_off(4) string_ids_size(4) string_ids_off(4) type_ids_size type_ids_off proto_ids_size proto_ids_off field_ids_size field_ids_off method_ids_size method_ids_off class_defs_size class_defs_off
    f = struct.unpack_from("<8sI20s" + "I" * 18, b, 0)
    return dict(version=f[0][4:7].decode(), adler_ok=(zlib.adler32(b[12:]) & 0xffffffff) == f[1], strings=f[9], types=f[11], protos=f[13], fields=f[15], methods=f[17], classes=f[19], size=f[3], real=len(b))
ok_all = True
for fn in sorted(os.listdir(os.path.join(R, "out", "build"))):
    if not fn.endswith(".apk"): continue
    pkg = fn[:-4]
    if pkg not in inv: continue
    r = inv[pkg]; orig = os.path.join(R, "apks_out", "apk", r["part"], *r["path"].lstrip("/").split("/"))
    zo = zipfile.ZipFile(orig); zn = zipfile.ZipFile(os.path.join(R, "out", "build", fn))
    A = {i.filename: i for i in zo.infolist()}; B = {i.filename: i for i in zn.infolist()}
    changed = sorted(n for n in A if n in B and n.endswith(".dex") and A[n].CRC != B[n].CRC)
    other = sorted(n for n in A if n in B and not n.endswith(".dex") and (A[n].CRC != B[n].CRC or A[n].compress_type != B[n].compress_type))
    line = f"{pkg:28s} changed dex: {len(changed)}  other changed entries: {other}"
    bad = []
    for n in changed:
        a = hdr(zo.read(n)); b = hdr(zn.read(n))
        diffs = [k for k in ("classes", "methods_lost", "version") if (k == "classes" and a["classes"] != b["classes"]) or (k == "version" and a["version"] != b["version"])]
        if b["methods"] < a["methods"] - 0 and False: diffs.append("methods")
        if not b["adler_ok"]: diffs.append("adler")
        if diffs: bad.append((n, diffs, a["classes"], b["classes"], a["methods"], b["methods"]))
        print(f"   {n:14s} classes {a['classes']:6d} -> {b['classes']:6d} | method_ids {a['methods']:6d} -> {b['methods']:6d} | strings {a['strings']:6d} -> {b['strings']:6d} | dex v{a['version']}->v{b['version']} | checksum {'ok' if b['adler_ok'] else 'BAD'}")
    print(line, "| PROBLEMS:" if bad else "| ok", bad if bad else "")
    ok_all &= not bad and not other
print("\nALL DEX CLASS COUNTS PRESERVED, NO NON-DEX ENTRY CHANGED:", ok_all)
