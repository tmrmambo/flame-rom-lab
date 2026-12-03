#!/usr/bin/env python3
"""imgtest.py <orig.img> <new.img> <patched.apk> <path-in-image> <outdir> [--apply]
Write a modified file INTO an ext4 image with the shared_blocks feature, no rw mount, touching only: the file's data blocks,
i_size (4 bytes of its inode) and, if needed, ee_start of single-block extents (self-dedup relocation).
 phase A (read-only): inode, extent map, blocks mapped by OTHER inodes, blocks mapped twice by THIS inode (self-dedup),
         blocks that would change, conflicts and how they are resolved.
 phase B (--apply): write, shrink i_size, verify (debugfs dump + sha256, e2fsck, image diff), emit a compact block patch.
"""
import sys, os, re, subprocess, hashlib, json, collections
orig, new, apk, path, out = sys.argv[1:6]; APPLY = "--apply" in sys.argv
BS = 4096; os.makedirs(out, exist_ok=True)
rep = {"path": path}
def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True); return (r.stdout or "") + (r.stderr or "")
def dbg(img, c): return sh(["debugfs", "-R", c, img])
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()
def save(): json.dump(rep, open(os.path.join(out, "report.json"), "w"), indent=1)
EXROW = re.compile(r"\s*(\d+)/\s*(\d+)\s+\d+/\s*\d+\s+(\d+)\s*-\s*(\d+)\s+(\d+)\s*-\s*(\d+)\s+(\d+)(.*)")
h = sh(["dumpe2fs", "-h", orig])
def hv(k):
    m = re.search(r"^" + re.escape(k) + r":\s+(.*)$", h, re.M); return m.group(1).strip() if m else None
n_inodes = int(hv("Inode count")); rep.update(features=hv("Filesystem features"), inodes=n_inodes, block_size=int(hv("Block size"))); assert rep["block_size"] == BS
st = dbg(orig, f"stat {path}")
ino = int(re.search(r"Inode:\s*(\d+)", st).group(1)); osize = int(re.search(r"Size:\s*(\d+)", st).group(1)); nsize = os.path.getsize(apk)
rep.update(inode=ino, orig_size=osize, new_size=nsize); print(f"inode {ino}, size {osize} -> {nsize}", flush=True)
if nsize > osize: rep["verdict"] = "too_large"; save(); print("NEW FILE IS LARGER"); sys.exit(2)
rows = [EXROW.match(l) for l in dbg(orig, f"ex {path}").split("\n")]; rows = [m for m in rows if m]
depth0 = all(m.group(1) == "0" and m.group(2) == "0" for m in rows); rep["extent_tree_depth0"] = depth0
ex = [(int(m.group(3)), int(m.group(5)), int(m.group(7)), "Uninit" in m.group(8)) for m in rows if m.group(1) == m.group(2)]
rep["extents"] = len(ex); rep["uninit_extents"] = sum(1 for e in ex if e[3]); nblk_old = sum(e[2] for e in ex)
def phys(l):
    for ls, ps, ln, un in ex:
        if ls <= l < ls + ln: return ps + (l - ls)
def ext_index(l):
    for k, (ls, ps, ln, un) in enumerate(ex):
        if ls <= l < ls + ln: return k
nblk_new = (nsize + BS - 1) // BS; rep.update(blocks_old=nblk_old, blocks_new=nblk_new); print("extents", ex, flush=True)
# ---- blocks this inode maps more than once (self-dedup)
p2l = collections.defaultdict(list)
for ls, ps, ln, un in ex:
    for j in range(ln): p2l[ps + j].append(ls + j)
groups = {p: l for p, l in p2l.items() if len(l) > 1}; mine = set(p2l)
rep["self_dedup_groups"] = len(groups); rep["self_dedup_examples"] = [[p, l] for p, l in list(groups.items())[:6]]
print("blocks mapped more than once by this inode:", len(groups), list(groups.items())[:3], flush=True)
# ---- blocks other inodes map
cmds = os.path.join(out, "ex_all.cmd"); open(cmds, "w").write("\n".join(f"ex <{i}>" for i in range(1, n_inodes + 1)) + "\n")
sec = {}; cur = None
for l in sh(["debugfs", "-f", cmds, orig]).split("\n"):
    mm = re.match(r"debugfs:\s+ex <(\d+)>", l)
    if mm: cur = int(mm.group(1)); sec[cur] = []; continue
    if cur is not None: sec[cur].append(l)
shared = collections.defaultdict(set); mn, mx = min(mine), max(mine)
for i, lines in sec.items():
    if i == ino: continue
    for l in lines:
        mm = EXROW.match(l)
        if mm and mm.group(1) == mm.group(2):
            ps, ln = int(mm.group(5)), int(mm.group(7))
            for b in range(max(ps, mn), min(ps + ln, mx + 1)):
                if b in mine: shared[b].add(i)
rep["shared_with_other_inodes"] = len(shared); print("blocks of the file also mapped by ANOTHER inode:", len(shared), flush=True)
# ---- what changes, what conflicts
data = open(apk, "rb").read()
blk = lambda l: data[l * BS:(l + 1) * BS].ljust(BS, b"\0")
f_old = open(orig, "rb"); changed = []; confl = []
for l in range(nblk_new):
    p = phys(l); f_old.seek(p * BS)
    if f_old.read(BS) != blk(l):
        changed.append(l)
        if p in shared: confl.append(["other-inode", l, p, sorted(shared[p])[:3]])
rep["changed_blocks"] = len(changed)
tail = [phys(l) for l in range(nblk_new, nblk_old)]; rep["tail_blocks_after_eof"] = len(tail)
spare = [p for p in tail if p not in groups and p not in shared]; rep["spare_tail_blocks"] = len(spare)
newphys = {}; edits = []
for p, logs in groups.items():
    inr = [l for l in logs if l < nblk_new]
    if len(inr) < 2: continue
    cnt = collections.Counter(blk(l) for l in inr)
    if len(cnt) == 1: continue
    keep = cnt.most_common(1)[0][0]
    for l in inr:
        if blk(l) == keep: continue
        k = ext_index(l)
        if depth0 and ex[k][2] == 1 and spare:
            t = spare.pop(0); newphys[l] = t; edits.append((k, t, l, p))
        else: confl.append(["self-dedup-unresolved", l, p, None])
rep["self_dedup_relocations"] = [[l, p, t, k] for k, t, l, p in edits]; rep["conflicts"] = len(confl); rep["conflict_examples"] = confl[:10]
print(f"changed blocks {len(changed)} of {nblk_new}; conflicts {len(confl)}; self-dedup relocations {len(edits)}; tail {len(tail)} spare {len(spare)}", flush=True)
for i in sorted({i for s in shared.values() for i in s})[:6]: rep.setdefault("sharing_names", {})[i] = dbg(orig, f"ncheck {i}").strip().split("\n")[-1][:140]
imap = dbg(orig, f"imap <{ino}>"); mm = re.search(r"located at block (\d+), offset 0x([0-9a-f]+)", imap)
inode_off = int(mm.group(1)) * BS + int(mm.group(2), 16); rep["inode_byte_offset"] = inode_off
def rd(off, n):
    f_old.seek(off); return int.from_bytes(f_old.read(n), "little")
ok_inode = (rd(inode_off + 4, 4) == osize and rd(inode_off + 0x6c, 4) == 0 and rd(inode_off + 40, 2) == 0xF30A and rd(inode_off + 46, 2) == 0 and rd(inode_off + 42, 2) == len(ex))
rep["inode_fields_ok"] = ok_inode
for k, (ls, ps, ln, un) in enumerate(ex):
    o = inode_off + 52 + 12 * k
    if not (rd(o, 4) == ls and rd(o + 4, 2) == ln and rd(o + 6, 2) == 0 and rd(o + 8, 4) == ps): ok_inode = False; rep["extent_record_mismatch"] = k
rep["inode_and_extent_records_match"] = ok_inode
rep["verdict"] = "dry_run_ok" if (not confl and ok_inode) else ("conflicts" if confl else "inode_mismatch"); print("inode check:", ok_inode, flush=True)
if APPLY and not confl and ok_inode:
    e2_before = sh(["e2fsck", "-fn", orig])
    with open(new, "r+b") as f:
        for l in range(nblk_new):
            f.seek(newphys.get(l, phys(l)) * BS); f.write(blk(l))
        for k, t, l, p in edits:
            f.seek(inode_off + 52 + 12 * k + 6); f.write((t >> 32).to_bytes(2, "little")); f.write((t & 0xFFFFFFFF).to_bytes(4, "little"))
        f.seek(inode_off + 4); f.write(nsize.to_bytes(4, "little"))
    dump = os.path.join(out, "dumped.apk"); dbg(new, f"dump {path} {dump}")
    rep.update(dumped_size=os.path.getsize(dump), dumped_sha256=sha(dump), patched_sha256=sha(apk)); rep["roundtrip_identical"] = rep["dumped_sha256"] == rep["patched_sha256"]
    e2_after = sh(["e2fsck", "-fn", new]); open(os.path.join(out, "e2fsck_before.txt"), "w").write(e2_before); open(os.path.join(out, "e2fsck_after.txt"), "w").write(e2_after)
    rep["e2fsck_new_lines"] = [l for l in e2_after.split("\n") if l.strip() and l not in e2_before.split("\n")]
    allowed = {newphys.get(l, phys(l)) for l in range(nblk_new)} | {inode_off // BS}
    diffblk = []; fo = open(orig, "rb"); fn = open(new, "rb"); i = 0
    while True:
        a = fo.read(BS * 256); b = fn.read(BS * 256)
        if not a: break
        if a != b:
            for k in range(0, len(a), BS):
                if a[k:k + BS] != b[k:k + BS]: diffblk.append(i + k // BS)
        i += len(a) // BS
    rep["image_diff_blocks"] = len(diffblk); rep["image_diff_outside_allowed"] = [b for b in diffblk if b not in allowed][:10]
    print("image block diff:", len(diffblk), "| outside file+inode block:", len(rep["image_diff_outside_allowed"]), "| roundtrip identical:", rep["roundtrip_identical"], flush=True)
    with open(os.path.join(out, "system_a.blockpatch"), "wb") as bp:
        bp.write(b"BLKP1\n"); bp.write(len(diffblk).to_bytes(4, "little"))
        with open(new, "rb") as fn2:
            for b in diffblk: fn2.seek(b * BS); bp.write(b.to_bytes(4, "little")); bp.write(fn2.read(BS))
    rep["blockpatch_bytes"] = os.path.getsize(os.path.join(out, "system_a.blockpatch"))
    rep["verdict"] = "applied_ok" if (rep["roundtrip_identical"] and not rep["image_diff_outside_allowed"]) else "applied_but_check_failed"
save(); print("VERDICT", rep["verdict"])
