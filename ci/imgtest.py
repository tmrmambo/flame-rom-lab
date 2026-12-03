#!/usr/bin/env python3
"""imgtest.py <orig.img> <new.img> <patched.apk> <path-in-image> <outdir> [--apply]
Trial: can a modified file be written INTO an ext4 image that has the shared_blocks feature, without a rw mount and without
changing anything but that file's data blocks and its i_size?
 phase A (read-only): inode, size, extent map, which of the file's blocks are also mapped by OTHER inodes, how many blocks
         would change, how many of those are shared (= conflicts).
 phase B (--apply and zero conflicts): overwrite the blocks in <new.img>, shrink i_size by a raw 4-byte write at the inode
         location reported by debugfs imap, then verify (debugfs dump + sha256, e2fsck -fn before/after, block diff).
"""
import sys, os, re, subprocess, hashlib, json, collections
orig, new, apk, path, out = sys.argv[1:6]; APPLY = "--apply" in sys.argv
BS = 4096; os.makedirs(out, exist_ok=True)
rep = {"path": path}
def sh(cmd, check=False):
    r = subprocess.run(cmd, capture_output=True, text=True, shell=isinstance(cmd, str))
    return (r.stdout or "") + (r.stderr or "")
def dbg(img, c): return sh(["debugfs", "-R", c, img])
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()
# ---- superblock facts
h = sh(["dumpe2fs", "-h", orig])
def hv(k):
    m = re.search(r"^" + re.escape(k) + r":\s+(.*)$", h, re.M); return m.group(1).strip() if m else None
n_inodes = int(hv("Inode count")); feats = hv("Filesystem features")
rep["features"] = feats; rep["inodes"] = n_inodes; rep["block_size"] = int(hv("Block size"))
assert rep["block_size"] == BS
# ---- the target inode
st = dbg(orig, f"stat {path}")
m = re.search(r"Inode:\s*(\d+)", st); ino = int(m.group(1)); rep["inode"] = ino
m = re.search(r"Size:\s*(\d+)", st); osize = int(m.group(1)); rep["orig_size"] = osize
nsize = os.path.getsize(apk); rep["new_size"] = nsize
print(f"inode {ino}, size {osize} -> {nsize}", flush=True)
if nsize > osize: print("NEW FILE IS LARGER: in-place write impossible"); rep["verdict"] = "too_large"; json.dump(rep, open(os.path.join(out, "report.json"), "w"), indent=1); sys.exit(2)
def extents(img, ref):
    t = dbg(img, f"ex {ref}")
    ex = []; maxlvl = 0; rows = []
    for l in t.split("\n"):
        mm = re.match(r"\s*(\d+)/\s*(\d+)\s+\d+/\s*\d+\s+(\d+)\s*-\s*(\d+)\s+(\d+)\s*-\s*(\d+)\s+(\d+)(.*)", l)
        if mm: rows.append((int(mm.group(1)), int(mm.group(2)), int(mm.group(3)), int(mm.group(5)), int(mm.group(7)), mm.group(8)))
    for lvl, mx, lstart, pstart, ln, fl in rows:
        if lvl == mx: ex.append((lstart, pstart, ln, "Uninit" in fl))
    return ex
ex = extents(orig, path)
rep["extents"] = len(ex); rep["uninit_extents"] = sum(1 for e in ex if e[3])
nblk_old = sum(e[2] for e in ex); print("extents", len(ex), "blocks", nblk_old, flush=True)
assert (osize + BS - 1) // BS <= nblk_old
# logical -> physical
def phys(l):
    for ls, ps, ln, un in ex:
        if ls <= l < ls + ln: return ps + (l - ls)
    return None
nblk_new = (nsize + BS - 1) // BS
rep["blocks_old"] = nblk_old; rep["blocks_new"] = nblk_new
# ---- who else maps these blocks (shared_blocks)
mine = set()
for ls, ps, ln, un in ex:
    mine.update(range(ps, ps + ln))
cmds = os.path.join(out, "ex_all.cmd"); open(cmds, "w").write("\n".join(f"ex <{i}>" for i in range(1, n_inodes + 1)) + "\n")
t = sh(["debugfs", "-f", cmds, orig])
sec = {}; cur = None
for l in t.split("\n"):
    mm = re.match(r"debugfs:\s+ex <(\d+)>", l)
    if mm: cur = int(mm.group(1)); sec[cur] = []; continue
    if cur is not None: sec[cur].append(l)
shared = collections.defaultdict(set); mn, mx = min(mine), max(mine)
for i, lines in sec.items():
    if i == ino: continue
    rows = []
    for l in lines:
        mm = re.match(r"\s*(\d+)/\s*(\d+)\s+\d+/\s*\d+\s+(\d+)\s*-\s*(\d+)\s+(\d+)\s*-\s*(\d+)\s+(\d+)", l)
        if mm and mm.group(1) == mm.group(2): rows.append((int(mm.group(5)), int(mm.group(7))))
    for ps, ln in rows:
        lo, hi = max(ps, mn), min(ps + ln, mx + 1)
        for b in range(lo, hi):
            if b in mine: shared[b].add(i)
rep["shared_blocks"] = len(shared); rep["inodes_sharing"] = sorted({i for s in shared.values() for i in s})[:50]
print("blocks of the file that are also mapped by another inode:", len(shared), "| other inodes:", len(rep["inodes_sharing"]), flush=True)
# ---- which logical blocks change
data = open(apk, "rb").read()
f_old = open(orig, "rb"); changed = []; confl = []
for l in range(nblk_new):
    p = phys(l)
    f_old.seek(p * BS); o = f_old.read(BS)
    nb = data[l * BS:(l + 1) * BS].ljust(BS, b"\0")
    if o != nb:
        changed.append((l, p))
        if p in shared: confl.append((l, p, sorted(shared[p])[:3]))
rep["changed_blocks"] = len(changed); rep["conflicts"] = len(confl); rep["conflict_examples"] = confl[:10]
tail = [phys(l) for l in range(nblk_new, nblk_old)]; rep["tail_blocks_after_eof"] = len(tail); rep["tail_shared"] = sum(1 for p in tail if p in shared)
print(f"blocks that differ: {len(changed)} of {nblk_new}; conflicts (differ AND shared): {len(confl)}; tail blocks past new EOF: {len(tail)} (shared: {rep['tail_shared']})", flush=True)
# names of the inodes that share, for the report
for i in rep["inodes_sharing"][:8]:
    rep.setdefault("sharing_names", {})[i] = dbg(orig, f"ncheck {i}").strip().split("\n")[-1][:140]
# ---- location of the inode on disk
imap = dbg(orig, f"imap <{ino}>"); print(imap.strip())
mm = re.search(r"located at block (\d+), offset 0x([0-9a-f]+)", imap)
inode_off = int(mm.group(1)) * BS + int(mm.group(2), 16); rep["inode_byte_offset"] = inode_off
f_old.seek(inode_off + 4); cur_sz = int.from_bytes(f_old.read(4), "little"); rep["i_size_lo_on_disk"] = cur_sz
f_old.seek(inode_off + 0x6c); hi_sz = int.from_bytes(f_old.read(4), "little"); rep["i_size_high_on_disk"] = hi_sz
ok_inode = (cur_sz == osize and hi_sz == 0); rep["inode_field_matches_stat"] = ok_inode
print("i_size at imap offset:", cur_sz, "(stat says", osize, ") high:", hi_sz, "->", "MATCH" if ok_inode else "MISMATCH", flush=True)
rep["verdict"] = "dry_run_ok" if (not confl and ok_inode) else ("conflicts" if confl else "inode_mismatch")
if APPLY and not confl and ok_inode:
    e2_before = sh(["e2fsck", "-fn", orig])
    with open(new, "r+b") as f:
        for l in range(nblk_new):
            f.seek(phys(l) * BS); f.write(data[l * BS:(l + 1) * BS].ljust(BS, b"\0"))
        f.seek(inode_off + 4); f.write(nsize.to_bytes(4, "little"))
    # verify
    dump = os.path.join(out, "dumped.apk"); dbg(new, f"dump {path} {dump}")
    rep["dumped_size"] = os.path.getsize(dump); rep["dumped_sha256"] = sha(dump); rep["patched_sha256"] = sha(apk)
    rep["roundtrip_identical"] = rep["dumped_sha256"] == rep["patched_sha256"]
    e2_after = sh(["e2fsck", "-fn", new])
    open(os.path.join(out, "e2fsck_before.txt"), "w").write(e2_before); open(os.path.join(out, "e2fsck_after.txt"), "w").write(e2_after)
    rep["e2fsck_before_tail"] = e2_before.strip().split("\n")[-6:]; rep["e2fsck_after_tail"] = e2_after.strip().split("\n")[-8:]
    # block diff of the two whole images: must be confined to the file's blocks + the one inode-table block
    allowed = {phys(l) for l in range(nblk_new)} | {inode_off // BS}
    diffblk = []; fo = open(orig, "rb"); fn = open(new, "rb"); i = 0
    while True:
        a = fo.read(BS * 256); b = fn.read(BS * 256)
        if not a: break
        if a != b:
            for k in range(0, len(a), BS):
                if a[k:k + BS] != b[k:k + BS]: diffblk.append(i + k // BS)
        i += len(a) // BS
    rep["image_diff_blocks"] = len(diffblk); rep["image_diff_outside_allowed"] = [b for b in diffblk if b not in allowed][:10]
    print("image block diff:", len(diffblk), "outside the file / inode block:", len(rep["image_diff_outside_allowed"]), "| roundtrip identical:", rep["roundtrip_identical"], flush=True)
    # a compact patch: block numbers + data, applicable to the pristine image on any machine
    with open(os.path.join(out, "system_a.blockpatch"), "wb") as bp:
        bp.write(b"BLKP1\n"); bp.write(len(diffblk).to_bytes(4, "little"))
        with open(new, "rb") as fn2:
            for b in diffblk:
                fn2.seek(b * BS); bp.write(b.to_bytes(4, "little")); bp.write(fn2.read(BS))
    rep["blockpatch_bytes"] = os.path.getsize(os.path.join(out, "system_a.blockpatch"))
    rep["verdict"] = "applied_ok" if (rep["roundtrip_identical"] and not rep["image_diff_outside_allowed"]) else "applied_but_check_failed"
json.dump(rep, open(os.path.join(out, "report.json"), "w"), indent=1)
print("VERDICT", rep["verdict"])
