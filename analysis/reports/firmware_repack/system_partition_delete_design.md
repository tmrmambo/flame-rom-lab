# `system` partition (ext4) file deletion: research + design (NOT executed)

Status: **design only**. Nothing in this document has been run against a real image this
session. `ci/repack_job.sh` was deliberately NOT edited (per the owner's instruction) -- this
is the draft that a future, explicitly-flagged `TOUCHED_PARTS+=" system"` step would implement.

> **ADDENDUM 2027-01-01:** the owner proposed a simpler alternative to everything below --
> `mount -o loop,rw` the image, do plain `cp`/`rm` file operations, `umount`, let the kernel
> handle inode/block bookkeeping and `shared_blocks` copy-on-write itself. This was tested for
> real in CI (`ci/mount_rw_test.sh`, runs `53114736906` and `53115730391`) against a disposable
> copy of the real `system_a.img`, twice (once via `mount -o loop,rw`, once via a manual
> `losetup` + `mount -t ext4 -o rw` retry to rule out the `loop` convenience option itself) --
> **both attempts failed outright**, `mount: ... wrong fs type, bad option, bad superblock`,
> exit 32. This matches long-standing, independently-reported upstream behavior: mainline Linux
> has never implemented write support for `EXT4_FEATURE_RO_COMPAT_SHARED_BLOCKS` -- it is a
> build-time-only, permanently-read-only-by-design ext4 feature (see e.g. the `linux-ext4`
> mailing list thread "About read-only feature EXT4_FEATURE_RO_COMPAT_SHARED_BLOCKS" and the
> widely-reported Android GSI "must strip `shared_blocks` to get a writable image" workaround).
> This is a genuine kernel limitation, not a CI permissions/environment quirk (`dmesg` itself was
> also blocked by the runner's own restrictions, so the exact kernel-side error text could not be
> captured, but the identical failure mode on two independent mount paths is already conclusive).
> **Verdict: the mount-rw alternative does not work, on this runner or (per the above evidence)
> on any mainline-kernel runner. This document's `debugfs` design is confirmed as the real,
> necessary method, not a fallback kept "just in case" -- it has since been implemented in
> `ci/repack_job.sh` steps 4d/4e (`ci/system_delete_check.py` / `system_delete_apply.sh` /
> `system_delete_restore_shared.py` / `check_e2fsck_diff.py`, 2027-01-01). This document is kept
> as the original research record; its "NOT executed" status line above describes this
> document's own session, not the later implementation.** Full evidence: `analysis/DECISIONS.md`
> 2027-01-01 entry "system partition edit mechanism: mount-rw tested and rejected".

Scope: make real the 23-file `system`-partition deletion that
`analysis/repack_remove_manifest.tsv` rows 30-52 already list for the DELETE-GUARDED
`com.google.android.adservices` APEX (see `analysis/DECISIONS.md`, FOLLOW-UP 2027-01-01 "real
`com.google.android.adservices` APEX"). That verdict established *what* to remove and *why*;
this document is the *how*, for an ext4 filesystem, which -- unlike `product`/`system_ext`/
`mi_ext`/`vendor` (all EROFS, handled by `fsck.erofs --extract` + `mkfs.erofs`, a generic
tree-level rebuild) -- has never had a working removal mechanism in this project.

---

## 1. Re-verified facts about `system_a.img` (not taken from memory)

Checked directly in the local repo rather than assumed from the 2026-12-03 note:

| fact | value | source |
|---|---|---|
| Format | ext4, feature `shared_blocks` set (plus `ext_attr dir_index filetype extent sparse_super large_file huge_file uninit_bg dir_nlink extra_isize`) | `apks_out/meta/image_facts.txt` (dumpe2fs header), re-confirmed identically in `dl/apks_art2` .. `dl/apks_art8`'s own `apks_out/meta/image_facts.txt` copies |
| Size | 1,399,504,896 bytes | same |
| Block size / count | 4096 bytes, 336,264 blocks | same |
| Inode count | 4,576 | same |
| Filesystem UUID | `213befe9-65c5-5b89-bc7f-0ec42b79e533` | identical across every one of the `apks_art2`..`apks_art8` CI-artifact copies |
| **Free blocks** | **1,022** (≈ 4 MB), unchanged | identical value and identical UUID in *every* `image_facts.txt` copy found in the repo, from the original 2026-12-03 run through the most recent `apks_art8` copy |

**Why the number is still 1,022 and not "131 KB less than before the HTMLViewer patch":** the
HTMLViewer image write-back (`run 47114682541`, 2026-12-03 k) never modified *the* canonical
`system_a.img` that later jobs build from. It produced its own ephemeral `system_new.img` +
`system_a.blockpatch` inside a throwaway CI work directory (`ci/imgtest_job.sh`'s `$W/work`),
which was archived as a one-off test artifact (`imgtest_out.tar.gz` / `dl/imgtest_art`) and
never fed back into the firmware pipeline. Every `apks_job.sh` run (including the most recent,
`apks_art8`) re-downloads the **original, unmodified** firmware from Xiaomi's servers from
scratch -- same UUID every time, proving it is the same untouched source image, not a
progressively-patched one. So "free space right now" for planning purposes is legitimately
still 1,022 blocks, re-confirmed rather than assumed.

**What could not be checked:** the actual `system_a.img` binary is not present anywhere on
this machine right now (repo-wide search for `*.img` found nothing) -- only the `dumpe2fs -h`
text header that earlier CI runs saved. That header is authoritative for the fields above
(they come straight from the superblock), but nothing requiring the real blocks/inode table
(e.g. a live `e2fsck -fn`, or `debugfs ex` against a target path) could be re-run this session
without first re-pulling the firmware through the existing `ci/apks_job.sh`/`ci/prep_mount.sh`
pipeline. No number beyond what's in `image_facts.txt` is asserted here.

**Why free space matters less for this task than it did for HTMLViewer:** the HTMLViewer
write-back needed spare blocks because it was writing a *new, different* (smaller, but still
new) file content into existing block positions, plus relocating a couple of self-dedup blocks
into the tail. A plain file **deletion** needs no new block allocation at all -- it only clears
bits in the block and inode bitmaps and shrinks the directory entry. If anything, deleting the
AdServices APEX container (9,450,090 bytes on disk) and its 22 siblings will *increase* free
space, not consume it. The 1,022-free-block headroom is worth recording for completeness, not
because deletion is blocked by it.

---

## 2. Does `debugfs` actually support deleting a file (unlink + deallocate)?

Researched against the upstream e2fsprogs `debugfs(8)` manual (Ubuntu/Debian manpages, which
track upstream verbatim) rather than guessed from the command names:

| command | what it actually does (from the manual) | relevant for this task? |
|---|---|---|
| `rm pathname` | Unlinks `pathname`. **If this drops the inode's link count to zero, deallocates the file** (inode + its data blocks) -- documented as behaving like the `unlink()` syscall. | **Yes -- this is the one command that does the complete job:** remove-directory-entry + free-inode + free-blocks, in one call, exactly the capability this project has never had for `system`. |
| `kill_file filespec` | Deallocates the inode and its blocks directly by inode/path, but explicitly does **not** remove any directory entry pointing at it -- the manual says to use `rm` instead if you want to unlink. | Not the right primitive here: it would leave a directory entry pointing at a freed inode (dangling), which is strictly worse than `rm`. Not used in the design below. |
| `freei filespec [num]` | Frees the inode(s) in the inode bitmap only -- does not touch data blocks or the directory entry. | Too low-level / partial; not used directly (covered by what `rm` already does internally). |
| `freeb block [count]` | Marks raw block number(s) as free in the block bitmap -- no knowledge of which inode(s), if any, still reference that block. | Used conceptually (this is what `rm` calls internally per block); also the reason for the risk below. |
| `setb block [count]` | Marks raw block number(s) as **allocated** -- the inverse of `freeb`, with the same no-inode-awareness. | Used in this design as the manual *fix-up* after `rm`, for exactly the shared-block case. |
| `stat` / `ex` / `imap` | Read-only inspection (inode fields, extent map, inode-table location) -- same commands the HTMLViewer method already relies on. | Used for the pre-check, unchanged from the existing method. |

So yes: **`debugfs -w`'s `rm` command is a real, documented, complete file-deletion primitive** --
unlike the HTMLViewer write-back method (which was a custom raw block-overwrite hack specifically
*because* no existing tool could shrink-and-rewrite a file cleanly without a full rw mount), file
deletion does not need to be reinvented at the block level. The open question is not "can
debugfs delete a file" (it can) but "is it safe to let it delete a file on *this* filesystem",
addressed next.

---

## 3. The real risk: `shared_blocks` has no reference counting

This is the one finding that changes the design from "just run `rm` 23 times" to "run `rm`, then
repair what it may have broken."

- Ext4's `shared_blocks` feature (`EXT4_FEATURE_RO_COMPAT_SHARED_BLOCKS` / libext2fs's
  `EXT2_FLAG_SHARE_DUP`) is a **build-time deduplication** feature: `e2fsdroid`, when Android
  packs a system image, can point two different files' extent maps at the very same physical
  block if their content is byte-identical, to save space. Multiple independent sources
  (the `afsr` tool's own description of Android ext4 images, and kernel-list/GitHub discussion of
  `EXT4_FEATURE_RO_COMPAT_SHARED_BLOCKS`) agree this is exactly why such images are mounted
  **read-only** in the first place: normal ext4 write paths have no idea a block can be legitimately
  referenced by more than one inode.
- Critically, **there is no reference-count field anywhere in the on-disk ext4 format for this** --
  the block bitmap is a single allocated/free bit per block, nothing more. This is precisely why
  this project's own HTMLViewer write-back script (`ci/imgtest.py`) could not just trust the tooling
  and instead had to brute-force scan every other inode's extent map (the `ex <i>` loop over all
  4,576/`n_inodes` inodes) to build its own shared-block table before touching anything -- the
  filesystem itself cannot answer "is this block still needed elsewhere" (`analysis/DECISIONS.md`,
  2026-12-03 k, "Preconditions checked by the script: no block of the file shared with ANOTHER
  inode").
- The practical consequence for deletion: `debugfs -w`'s `rm` frees every block in the deleted
  inode's own extent map via the same kind of blind bitmap-clear as `freeb` -- it has no way to
  check whether one of those physical blocks is *also* mapped by some other, **surviving** inode.
  If any of the 23 AdServices files happens to share a block with a file that is **not** on the
  delete list, `rm` would incorrectly mark that block free, even though the surviving file still
  points at it. Nothing overwrites that block in this one-shot deletion-only operation, so the data
  is not corrupted immediately -- but the block bitmap becomes wrong, and a later allocation (e.g.
  a future repack step writing something else into the image) could legitimately reuse and
  overwrite it, silently corrupting the surviving file.
- This is structurally the *same* hazard the HTMLViewer write-back already had to handle (its own
  "self-dedup" case, where one inode mapped two of its own logical positions to the same physical
  block) -- except here the sharing, if it exists at all, would be with a **different, surviving**
  inode, which is a strictly worse case: self-dedup only risked that inode's own data, sharing with
  a survivor risks someone else's file.
- Limitation stated plainly: this analysis is based on the documented behavior of `shared_blocks`
  and of `debugfs`'s commands (manual pages + independent third-party descriptions of the feature),
  not on reading e2fsprogs's `kill_file`/`rm` C source directly in this session. No number of
  actually-shared blocks for these specific 23 files is claimed here -- that can only come from
  running the pre-check in section 4 against the real image.

**This is exactly why the design below does not simply call `rm` 23 times and declare victory.**

---

## 4. Concrete deletion design for the 23 `com.google.android.adservices` files

All 23 target paths come from `analysis/repack_remove_manifest.tsv` rows 30-52 (partition
`system`): the `.apex` container, 8 systemserverclasspath odex/vdex/.fsv_meta siblings, and 14
boot-image-extension files (`arm`/`arm64`/top-level `.vdex`, each with its own `.fsv_meta`).

### Phase 0 -- get a working copy

Never operate on the only copy. Exactly the same pattern `ci/imgtest_job.sh` already uses:

```bash
cp "$W/parts/system_a.img" "$W/system_orig.img"   # read-only reference, for the before/after diff
cp "$W/parts/system_a.img" "$W/system_new.img"    # the copy that gets modified
```

### Phase 1 -- read-only pre-check (must pass before anything is written)

A new script, conceptually `ci/system_delete_check.py <system_orig.img> <targets.tsv> <outdir>`,
reusing the exact inode/extent-reading helpers already proven in `ci/imgtest.py` (the `dbg()`
wrapper, the `EXROW` extent-line regex, the all-inodes `ex <i>` sweep):

```python
import subprocess, re, json, collections

BS = 4096
EXROW = re.compile(r"\s*(\d+)/\s*(\d+)\s+\d+/\s*\d+\s+(\d+)\s*-\s*(\d+)\s+(\d+)\s*-\s*(\d+)\s+(\d+)(.*)")

def dbg(img, cmd):
    r = subprocess.run(["debugfs", "-R", cmd, img], capture_output=True, text=True)
    return (r.stdout or "") + (r.stderr or "")

def extents_of(img, path):
    rows = [EXROW.match(l) for l in dbg(img, f"ex {path}").split("\n")]
    rows = [m for m in rows if m]
    depth0 = all(m.group(1) == "0" and m.group(2) == "0" for m in rows)
    ex = [(int(m.group(3)), int(m.group(5)), int(m.group(7))) for m in rows if m.group(1) == m.group(2)]
    return ex, depth0

def stat_fields(img, path):
    st = dbg(img, f"stat {path}")
    ino = int(re.search(r"Inode:\s*(\d+)", st).group(1))
    links = int(re.search(r"Links:\s*(\d+)", st).group(1))
    size = int(re.search(r"Size:\s*(\d+)", st).group(1))
    return ino, links, size

def main(img, targets):
    report = {"targets": [], "abort": False, "abort_reasons": []}
    target_inodes = {}
    for path in targets:
        try:
            ino, links, size = stat_fields(img, path)
        except Exception as e:
            report["abort"] = True
            report["abort_reasons"].append(f"{path}: stat FAILED ({e}) -- manifest vs. real tree have diverged")
            continue
        if links != 1:
            report["abort"] = True
            report["abort_reasons"].append(
                f"{path}: inode {ino} has Links={links}, not 1 -- unexpected hard link, "
                f"'rm' would only drop one reference and NOT deallocate; needs human review before proceeding"
            )
        ex, depth0 = extents_of(img, path)
        if not depth0:
            report["abort"] = True
            report["abort_reasons"].append(f"{path}: extent tree depth != 0 -- not the simple case this check assumes")
        target_inodes[ino] = {"path": path, "extents": ex, "size": size}
        report["targets"].append({"path": path, "inode": ino, "links": links, "size": size, "extents": ex})

    # physical-block -> set of inode numbers, built from EVERY inode in the filesystem (the same
    # brute-force sweep ci/imgtest.py already runs for its self-dedup/other-inode check -- there is
    # no shortcut; shared_blocks carries no reference-count metadata to query directly).
    n_inodes = int(re.search(r"Inode count:\s*(\d+)", dbg(img, "show_super_stats -h")).group(1))
    owners = collections.defaultdict(set)
    target_phys = collections.defaultdict(set)  # phys block -> set of target inodes mapping it
    for ino in target_inodes:
        for ls, ps, ln in target_inodes[ino]["extents"]:
            for j in range(ln):
                target_phys[ps + j].add(ino)
    all_target_blocks = set(target_phys)
    lo, hi = min(all_target_blocks), max(all_target_blocks)
    cmds = "\n".join(f"ex <{i}>" for i in range(1, n_inodes + 1))
    open("/tmp/ex_all.cmd", "w").write(cmds + "\n")
    sec, cur = {}, None
    for l in subprocess.run(["debugfs", "-f", "/tmp/ex_all.cmd", img], capture_output=True, text=True).stdout.split("\n"):
        m = re.match(r"debugfs:\s+ex <(\d+)>", l)
        if m:
            cur = int(m.group(1)); sec[cur] = []
        elif cur is not None:
            sec[cur].append(l)
    for i, lines in sec.items():
        for l in lines:
            m = EXROW.match(l)
            if m and m.group(1) == m.group(2):
                ps, ln = int(m.group(5)), int(m.group(7))
                for b in range(max(ps, lo), min(ps + ln, hi + 1)):
                    if b in all_target_blocks:
                        owners[b].add(i)

    shared_with_survivor = {}   # block -> sorted list of surviving inode numbers that still need it
    for b, ino_set in owners.items():
        survivors = sorted(i for i in ino_set if i not in target_inodes)
        if survivors:
            shared_with_survivor[b] = survivors
    report["shared_with_survivor_blocks"] = {b: v for b, v in shared_with_survivor.items()}
    report["shared_with_survivor_count"] = len(shared_with_survivor)
    report["verdict"] = "BLOCKED" if report["abort"] else "OK_WITH_RESTORE_LIST"
    json.dump(report, open("precheck_report.json", "w"), indent=1)
    return report
```

This mirrors the HTMLViewer method's own precondition checks (`analysis/DECISIONS.md` 2026-12-03 k:
"no block of the file shared with ANOTHER inode") but inverted for deletion: instead of treating any
sharing as an unconditional abort, it separates "shared only among the 23 files being deleted
together" (harmless -- both will be gone) from "shared with a surviving inode" (must be restored,
see Phase 3). The only hard abort conditions are a missing target (manifest vs. tree diverged,
exactly how `ci/repack_job.sh`'s existing remove-manifest loop already fails loud for EROFS), a
link count other than 1, or a non-flat extent tree.

### Phase 2 -- the actual deletion (only runs if Phase 1's verdict is not `BLOCKED`)

```bash
debugfs -w -f - "$W/system_new.img" <<'EOF' | tee "$OUT/rm_log.txt"
rm /apex/com.google.android.adservices_compressed.apex
rm /framework/oat/arm64/apex@com.android.adservices@javalib@service-adservices.jar@classes.odex
rm /framework/oat/arm64/apex@com.android.adservices@javalib@service-adservices.jar@classes.odex.fsv_meta
rm /framework/oat/arm64/apex@com.android.adservices@javalib@service-adservices.jar@classes.vdex
rm /framework/oat/arm64/apex@com.android.adservices@javalib@service-adservices.jar@classes.vdex.fsv_meta
rm /framework/oat/arm64/apex@com.android.adservices@javalib@service-sdksandbox.jar@classes.odex
rm /framework/oat/arm64/apex@com.android.adservices@javalib@service-sdksandbox.jar@classes.odex.fsv_meta
rm /framework/oat/arm64/apex@com.android.adservices@javalib@service-sdksandbox.jar@classes.vdex
rm /framework/oat/arm64/apex@com.android.adservices@javalib@service-sdksandbox.jar@classes.vdex.fsv_meta
rm /framework/arm/boot-framework-adservices.art
rm /framework/arm/boot-framework-adservices.art.fsv_meta
rm /framework/arm/boot-framework-adservices.oat
rm /framework/arm/boot-framework-adservices.oat.fsv_meta
rm /framework/arm/boot-framework-adservices.vdex
rm /framework/arm/boot-framework-adservices.vdex.fsv_meta
rm /framework/arm64/boot-framework-adservices.art
rm /framework/arm64/boot-framework-adservices.art.fsv_meta
rm /framework/arm64/boot-framework-adservices.oat
rm /framework/arm64/boot-framework-adservices.oat.fsv_meta
rm /framework/arm64/boot-framework-adservices.vdex
rm /framework/arm64/boot-framework-adservices.vdex.fsv_meta
rm /framework/boot-framework-adservices.vdex
rm /framework/boot-framework-adservices.vdex.fsv_meta
EOF
```

(The rows are taken verbatim, in manifest order, from `analysis/repack_remove_manifest.tsv` rows
30-52; a real implementation would generate this heredoc from the manifest, the same way step 4b
of `ci/repack_job.sh` already drives its `rm -f` loop from a TSV rather than hand-listing paths.)

### Phase 3 -- restore any block `rm` incorrectly freed

```bash
python3 - "$W/system_new.img" precheck_report.json <<'PYEOF'
import json, subprocess, sys
img, report_path = sys.argv[1], sys.argv[2]
report = json.load(open(report_path))
for block in report["shared_with_survivor_blocks"]:
    subprocess.run(["debugfs", "-w", "-R", f"setb {block}", img], check=True)
    print(f"restored allocation bit for block {block} "
          f"(still used by surviving inode(s) {report['shared_with_survivor_blocks'][block]})")
PYEOF
```

This step is the deletion analogue of the HTMLViewer method's self-dedup relocation (`ci/imgtest.py`'s
`edits` list + the `ee_start` rewrite) -- there, the fix was to move a shared extent to a spare tail
block; here, the fix is simpler (the surviving inode's own extent map is never touched by `rm`, it
still correctly points at the same physical block -- only the bitmap bit was wrong), so a single
`setb` per affected block is sufficient. If `report["shared_with_survivor_count"]` is 0 (the
expected, but not yet confirmed, outcome for these 23 files), this phase is a no-op.

### Phase 4 -- verification (must be the CI gate, not a formality)

```bash
e2fsck -fn "$W/system_orig.img" > "$OUT/e2fsck_before.txt" 2>&1
e2fsck -fn "$W/system_new.img"  > "$OUT/e2fsck_after.txt"  2>&1
diff "$OUT/e2fsck_before.txt" "$OUT/e2fsck_after.txt" > "$OUT/e2fsck_diff.txt" || true
for p in <the 23 paths>; do
  debugfs -R "stat $p" "$W/system_new.img" 2>&1 | grep -q "File not found" \
    || { echo "STILL PRESENT: $p"; exit 1; }
done
```

Acceptance rule, deliberately stricter than the HTMLViewer precedent: every new line in
`e2fsck_diff.txt` must be individually accounted for (expected: "Free blocks count wrong" /
"Free inodes count wrong" messages whose magnitude matches the 23 deleted inodes' block/inode
counts -- these two counters are summary fields e2fsck always recomputes and are benign, the
same class of harmless note the HTMLViewer run got for `i_size`). **Any other new finding --
"Block bitmap differences" for a block outside the restore list, "Inode bitmap differences",
a directory-entry or link-count complaint, anything under "Pass 3" (directory connectivity) or
"Pass 4" (reference counts) -- must fail the job outright and block the rest of the repack
pipeline (the `mkfs.erofs`/`lpmake` steps never run).** This is a hard gate, not a warning to
read later.

---

## 5. Draft step for `ci/repack_job.sh` (not merged -- reference only)

If and when this is wired in, it is its own numbered step, gated behind the `system` partition
actually being added to `TOUCHED_PARTS` (a deliberate, flagged scope change, matching this
project's own precedent for the `vendor`/`mi_thermald` addition on 2026-12-25 -- not a silent
extension):

```bash
# == 4d. system (ext4): delete DELETE-GUARDED files per analysis/repack_remove_manifest.tsv's
#        `system`-partition rows. Unlike 4b (EROFS rm -f on an extracted tree), this edits the
#        RAW ext4 IMAGE directly with debugfs -- there is no extract/rebuild cycle for ext4 here.
#        See analysis/reports/firmware_repack/system_partition_delete_design.md for the full
#        research and the reason every step below exists.
if grep -q '^system	' "$REMOVE_MANIFEST"; then
  log "== 4d. system (ext4) file deletion via debugfs -- DELETE-GUARDED items only"
  cp "parts/system_a.img" "parts/system_a.img.precheck"
  python3 "$HERE/ci/system_delete_check.py" "parts/system_a.img.precheck" "$REMOVE_MANIFEST" "$OUT" \
    || { log "system delete pre-check BLOCKED -- see $OUT/precheck_report.json"; exit 1; }
  VERDICT=$(python3 -c "import json;print(json.load(open('$OUT/precheck_report.json'))['verdict'])")
  [ "$VERDICT" = "BLOCKED" ] && { log "system delete pre-check verdict=BLOCKED, stopping"; exit 1; }
  cp "parts/system_a.img" "parts/system_a.img.orig"          # Phase 0 reference copy
  bash "$HERE/ci/system_delete_apply.sh" "parts/system_a.img" "$REMOVE_MANIFEST" "$OUT" \
    || { log "system delete apply FAILED"; exit 1; }
  python3 "$HERE/ci/system_delete_restore_shared.py" "parts/system_a.img" "$OUT/precheck_report.json"
  e2fsck -fn "parts/system_a.img.orig" > "$OUT/e2fsck_system_before.txt" 2>&1
  e2fsck -fn "parts/system_a.img"      > "$OUT/e2fsck_system_after.txt"  2>&1
  python3 "$HERE/ci/check_e2fsck_diff.py" "$OUT/e2fsck_system_before.txt" "$OUT/e2fsck_system_after.txt" \
    || { log "system e2fsck -fn gate FAILED -- unexplained filesystem diff, stopping before lpmake"; exit 1; }
  log "system (ext4) deletion verified clean"
fi
```

`ci/system_delete_check.py`, `ci/system_delete_apply.sh` (the Phase-2 heredoc, generated from the
manifest), `ci/system_delete_restore_shared.py` (Phase 3) and `ci/check_e2fsck_diff.py` (Phase 4's
strict-diff gate) are the scripts sketched in section 4 above -- none of them exist as real files
yet; this is the integration shape, not a claim that they were written and merged this session.

---

## 6. Risk assessment

**This is a materially higher-risk class of change than every EROFS removal already shipped by
this project**, and should be treated that way:

- **EROFS removal (`product`/`system_ext`/`mi_ext`/`vendor`, already working):** `fsck.erofs
  --extract` unpacks the whole partition to an ordinary directory tree, `rm -f` deletes an
  ordinary file on that tree, `mkfs.erofs` rebuilds the *entire* partition image fresh from
  whatever files remain. There is no way to leave the EROFS image in a half-consistent state --
  either `mkfs.erofs` produces a complete, internally-consistent image from the files that exist
  at that moment, or it fails outright. The filesystem's internal metadata (its equivalent of
  inode/block tables) is entirely regenerated, not hand-edited.
- **ext4 deletion on `system` (this document):** there is no extract/rebuild cycle available --
  `mke2fs`/`e2fsdroid` exist in CI but rebuilding from a tree was explicitly ruled out as a much
  larger undertaking than this task (and was never what the HTMLViewer precedent did either).
  The design above instead hand-edits live on-disk metadata (directory entries, the inode
  bitmap, the block bitmap) with a general-purpose debugger. A mistake here does not just
  produce "wrong content" (the failure mode of a bad EROFS rebuild, or of the HTMLViewer
  block-overwrite going wrong) -- it can produce a **structurally inconsistent filesystem**:
  a block silently freed out from under a file that still needs it, a directory entry pointing
  at a deallocated inode, or (if `rm` were ever run against a multiply-linked inode by mistake)
  a file that looks deleted in one place but is still fully present and consuming space in
  another. These are exactly the class of error `e2fsck` exists to detect, which is precisely
  why this design makes `e2fsck -fn` mandatory and CI-blocking rather than advisory.
- **The specific, now-documented hazard unique to this filesystem** is `shared_blocks`' lack of
  reference counting (section 3): a naive `rm` can silently mis-clear a bit for a block a
  surviving file still needs. The design's Phase 1 pre-check and Phase 3 restore step exist
  specifically to close that gap; if Phase 1 ever reports `shared_with_survivor_count == 0` for
  all 23 files (plausible, since the APEX/odex/vdex/boot-image files are each other's own
  distinct, AOT-generated content, unlikely to byte-match anything in `product`, `priv-app`, or
  elsewhere) that would be reassuring, but it is a thing to verify against the real image, not to
  assume.
- **Recommendation: yes, hold `system`/ext4 changes to a stricter bar than the EROFS partitions.**
  Concretely:
  1. `e2fsck -fn` after *any* ext4 `system` edit must be a **CI-blocking gate with a strict
     diff allowlist** (section 4, Phase 4), not just logged for a human to read later the way
     the HTMLViewer run's single i_size remark was (that was fine for a one-off proof-of-concept;
     it should not be the bar for something that goes into the real repack pipeline).
  2. Every such change needs its own Phase-1-style pre-check (this document's section 4) run
     fresh against the real image before any `debugfs -w` write -- not reused from a prior
     session, since the exact set of shared blocks can only be determined by reading the live
     extent/bitmap state of the actual file being touched.
  3. Given there is now exactly one working method for each fs type (EROFS: extract+rebuild;
     ext4: hand-edit+repair-check), any *future* `system`-partition change beyond this one
     (the task explicitly says not to generalize this into `ci/repack_job.sh`'s full flow yet)
     should re-run this same two-phase precheck/apply/verify shape rather than assume the 23-file
     case generalizes for free -- a different target file (e.g. one with a non-flat extent tree,
     or an actual hard link) would trip one of this design's abort conditions and needs its own
     look, not a rubber-stamp re-run.
  4. The standing project-wide caveat still applies and is not weakened by any of the above:
     the only fully dispositive test for this or any other REMOVE/DELETE-GUARDED verdict in this
     project is a real device boot, which has not happened for anything yet.

---

## 7. What this document does NOT claim

- It does not claim the 23-file deletion has been run, even once, against the real
  `system_a.img` this session (no `.img` binary was available locally to run it against).
- It does not claim `shared_with_survivor_count` is 0 for these 23 files -- that is an empirical
  question Phase 1 answers, not assumed here.
- It does not claim `ci/repack_job.sh` has been edited -- section 5's code block is reference
  material for a future change, left out of the script per this task's instruction.
- It does not claim e2fsdroid/mke2fs-based full ext4 rebuild was evaluated as an alternative in
  depth -- the debugfs hand-edit approach was chosen because it is the same category of method
  already proven for `system_a.img` by the HTMLViewer write-back, not because a tree-rebuild
  alternative was ruled out on its merits.
