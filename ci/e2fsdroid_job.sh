#!/usr/bin/env bash
# e2fsdroid_job.sh <firmware_url>
#
# FOLLOW-UP 2027-01-01 (owner's new idea): feasibility test of feeding e2fsdroid's `-d <base_fs>`
# with a BaseFS map generated from THIS PROJECT'S OWN pre-edit system_a.img (which we fully own),
# instead of Xiaomi's lost internal build-time map, to see whether untouched files' physical block
# positions reproduce when rebuilding system_a.img with the htmlviewer+AdServices edits applied.
#
# FOLLOW-UP 2027-01-02: (a) prefer a prebuilt mke2fs/e2fsdroid binary (GitHub Release asset, see
# ci/e2fsdroid_build_job.sh) over rebuilding from source every run (step 0 below), and (b) append
# a real AVB hashtree footer (no FEC, same recipe ci/repack_job.sh already uses for
# product/system_ext/mi_ext/vendor and, since the 2027-01-01 "close the hashtree gap" follow-up,
# for the debugfs route's own system_a.img too) to this job's own rebuilt image (step 10 below) --
# this is what makes the size comparison against the debugfs route fair: the debugfs route's
# shipped system_a.img already carries such a footer, this job's output did not until now.
#
# This does NOT touch ci/repack_job.sh. It is a standalone, disposable verification job.
# See analysis/DECISIONS.md "FOLLOW-UP 2027-01-01: feasibility of rebuilding system_a.img from
# scratch with the real AOSP mke2fs/e2fsdroid toolchain" for the prior research this builds on,
# and the same file's second 2027-01-01 FOLLOW-UP entry for the first real, empirical result.
set -uo pipefail
URL="${1:?firmware url required}"
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
W="$HOME/work"; mkdir -p "$W"; cd "$W"
OUT="$HERE/e2fsdroid_out"; mkdir -p "$OUT"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$OUT/log.txt"; }

log "== 0. get e2fsdroid + mke2fs: try a prebuilt GitHub Release binary first, build from source as fallback"
# FOLLOW-UP 2027-01-02 (owner request): eliminate the per-run source-build cost. The release
# asset below was produced by ci/e2fsdroid_build_job.sh (mode=e2fsdroid_build_bin) with the same
# 4 build-time fixes this file used to re-apply every run. This ONLY removes the build-time cost;
# it changes nothing about the 7 separate run-time/invocation bugs fixed further down in this
# script (the -e flag, AdServices path prefix, ext4 feature negotiation, orphan_file,
# shared_blocks, -N inode count) -- those are parameter-level issues that apply equally whether
# the binary was downloaded prebuilt or compiled fresh, and are NOT skipped here.
REL_TAG="e2fsdroid-prebuilt-2027-01-02"
REL_BASE="https://github.com/tmrmambo/flame-rom-lab/releases/download/$REL_TAG"
FETCH_OK=0
if curl -fsSL --retry 3 -o "$BIN/e2fsdroid_built" "$REL_BASE/e2fsdroid_built" \
   && curl -fsSL --retry 3 -o "$BIN/mke2fs_built" "$REL_BASE/mke2fs_built" \
   && chmod +x "$BIN/e2fsdroid_built" "$BIN/mke2fs_built" \
   && "$BIN/mke2fs_built" -V > "$OUT/mke2fs_version.txt" 2>&1; then
  FETCH_OK=1
  log "downloaded prebuilt mke2fs/e2fsdroid from GitHub Release '$REL_TAG' -- skipping source build"
  cat "$OUT/mke2fs_version.txt" | tee -a "$OUT/log.txt"
else
  log "prebuilt download/verify from release '$REL_TAG' FAILED -- falling back to building from source (LonelyFool/e2fsdroid_and_mke2fs)"
fi

if [ "$FETCH_OK" -ne 1 ]; then
  sudo apt-get update -qq
  sudo apt-get install -y -qq clang zlib1g-dev android-sdk-libsparse-utils 2>&1 | tail -n 5
  for pkg in libsepol-dev libsepol2-dev libsepol1-dev; do
    if sudo apt-get install -y -qq "$pkg" 2>>"$OUT/apt_sepol.txt"; then
      log "installed $pkg (provides sepol.h for libselinux's host build)"
      break
    fi
  done
  git clone --depth 1 https://github.com/LonelyFool/e2fsdroid_and_mke2fs.git "$W/e2fsdroid_src" > "$OUT/clone.txt" 2>&1
  CLONE_RC=$?
  log "clone exit=$CLONE_RC"
  if [ "$CLONE_RC" -ne 0 ]; then
    log "CLONE FAILED -- see clone.txt. Stopping (build step cannot proceed)."
    cat "$OUT/clone.txt" | tee -a "$OUT/log.txt"
    tar -czf "$HERE/e2fsdroid_out.tar.gz" -C "$HERE" e2fsdroid_out
    exit 1
  fi
  # --- 4 real, confirmed build-time bugs/gaps in this third-party build script on x86_64
  #     ubuntu-latest; route around each rather than giving up the whole build.
  # (a) e2fsprogs/lib/ext2fs's own compile line hardcodes an absolute "-I/2/include" instead of
  #     the correct repo-relative "../../../include" every OTHER compile line uses.
  sed -i 's#-I/2/include#-I../../../include#' "$W/e2fsdroid_src/make.sh"
  # (b) liblog/logger_write.cpp uses std::unique_lock without including <mutex>.
  sed -i '1i #include <mutex>' "$W/e2fsdroid_src/liblog/logger_write.cpp"
  # (d) include/cutils/threads.h redeclares "extern pid_t gettid();" without glibc's __THROW --
  #     conflicts with glibc >= 2.30's own declaration.
  sed -i 's/extern pid_t gettid();/\/\/ removed: glibc >= 2.30 unistd.h already declares gettid() with __THROW, conflicting otherwise/' \
    "$W/e2fsdroid_src/include/cutils/threads.h"
  # (c) the script's own zlib build step is gated behind arm/aarch64 -- skipped on x86_64, yet
  #     both final link commands unconditionally reference "zlib/libz.a".
  SYS_LIBZ=$(find /usr/lib /usr/lib/x86_64-linux-gnu -name 'libz.a' 2>/dev/null | head -n1)
  if [ -n "$SYS_LIBZ" ]; then
    cp "$SYS_LIBZ" "$W/e2fsdroid_src/zlib/libz.a"
    log "workaround (c): copied system $SYS_LIBZ -> e2fsdroid_src/zlib/libz.a (script's own arm/aarch64-only zlib build step never produces this on x86_64)"
  else
    log "workaround (c) FAILED: no system libz.a found even after installing zlib1g-dev -- build will likely still fail at the final link step"
  fi
  ( cd "$W/e2fsdroid_src" && bash make.sh ) > "$OUT/build.txt" 2>&1
  BUILD_RC=$?
  log "build.sh exit=$BUILD_RC"
  E2FSDROID_BIN="$W/e2fsdroid_src/e2fsprogs/contrib/android/e2fsdroid"
  MKE2FS_BIN="$W/e2fsdroid_src/e2fsprogs/misc/mke2fs"
  if [ ! -x "$E2FSDROID_BIN" ] || [ ! -x "$MKE2FS_BIN" ]; then
    log "BUILD FAILED: one or both binaries not produced (e2fsdroid present=$([ -x "$E2FSDROID_BIN" ] && echo yes || echo no), mke2fs present=$([ -x "$MKE2FS_BIN" ] && echo yes || echo no))"
    log "-- last 80 lines of build.txt:"
    tail -n 80 "$OUT/build.txt" | tee -a "$OUT/log.txt"
    tar -czf "$HERE/e2fsdroid_out.tar.gz" -C "$HERE" e2fsdroid_out
    exit 1
  fi
  cp "$E2FSDROID_BIN" "$BIN/e2fsdroid_built"
  cp "$MKE2FS_BIN" "$BIN/mke2fs_built"
  log "build OK: $($BIN/e2fsdroid_built 2>&1 | head -n1 || true)"
  "$BIN/mke2fs_built" -V 2>&1 | tee "$OUT/mke2fs_version.txt"
fi

log "== 1. download + extract super.img -> parts/system_a.img (this project's own OS3 target, pre-edit, fully owned)"
aria2c -x16 -s16 -k8M --file-allocation=none --summary-interval=0 --console-log-level=warn -o fw.tgz "$URL" || { log "DOWNLOAD FAILED"; exit 1; }
tar -xzf fw.tgz --strip-components=1 --wildcards '*/images/super.img' && rm -f fw.tgz
if file images/super.img | grep -qi sparse; then
  simg2img images/super.img super.raw || { log "simg2img FAILED"; exit 1; }
else
  mv images/super.img super.raw
fi
mkdir -p parts
lpunpack super.raw parts > "$OUT/lpunpack.txt" 2>&1
LP_RC=$?
log "lpunpack exit=$LP_RC"
if [ ! -s parts/system_a.img ]; then log "parts/system_a.img MISSING after lpunpack -- stopping"; tail -n 40 "$OUT/lpunpack.txt"; exit 1; fi
cp parts/system_a.img "$W/system_a_original.img"
ORIG_SIZE=$(stat -c%s "$W/system_a_original.img")
sha256sum "$W/system_a_original.img" | tee "$OUT/original.sha256"
log "original system_a.img size=$ORIG_SIZE bytes"

log "== 2. real superblock parameters of THIS ACTUAL original image (not guessed, not from an old note)"
dumpe2fs -h "$W/system_a_original.img" > "$OUT/dumpe2fs_original.txt" 2>&1
cat "$OUT/dumpe2fs_original.txt" | tee -a "$OUT/log.txt"
BLOCK_SIZE=$(awk -F': +' '/^Block size:/{print $2}' "$OUT/dumpe2fs_original.txt")
BLOCK_COUNT=$(awk -F': +' '/^Block count:/{print $2}' "$OUT/dumpe2fs_original.txt")
INODE_COUNT=$(awk -F': +' '/^Inode count:/{print $2}' "$OUT/dumpe2fs_original.txt")
INODE_SIZE=$(awk -F': +' '/^Inode size:/{print $2}' "$OUT/dumpe2fs_original.txt")
FS_UUID=$(awk -F': +' '/^Filesystem UUID:/{print $2}' "$OUT/dumpe2fs_original.txt")
HASH_SEED=$(awk -F': +' '/^Directory Hash Seed:/{print $2}' "$OUT/dumpe2fs_original.txt")
FEATURES=$(awk -F': +' '/^Filesystem features:/{print $2}' "$OUT/dumpe2fs_original.txt")
log "parsed: block_size=$BLOCK_SIZE block_count=$BLOCK_COUNT inode_count=$INODE_COUNT inode_size=$INODE_SIZE uuid=$FS_UUID hash_seed=$HASH_SEED"
log "parsed features: $FEATURES"
# Build an -O feature string: keep every real feature word, turn OFF anything mke2fs would default-ON
# that this image does NOT have (resize_inode, flex_bg are the two known absentees per prior research;
# re-verify against the real $FEATURES string rather than assume).
#
# EXCEPT shared_blocks: re-verified for real (run 53135192257, this fix's own prior attempt, failed
# with "Invalid filesystem option set" even AFTER the orphan_file drop) by cloning
# LonelyFool/e2fsdroid_and_mke2fs and reading its vendored e2fsprogs 1.45.4 source directly --
# misc/mke2fs.c's edit_feature() rejects any -O token against its own "ok_features" bitmask
# (mke2fs.c lines ~1162-1174), and that bitmask never includes EXT4_FEATURE_RO_COMPAT_SHARED_BLOCKS
# (grepped misc/mke2fs.c and all of contrib/android/*.c for SHARED_BLOCKS/shared_blocks: zero hits in
# either). lib/e2p/feature.c DOES parse the string to a valid bit (so it's not an "unknown token" like
# orphan_file was) and lib/ext2fs/ext2fs.h's EXT2_LIB_FEATURE_RO_COMPAT_SUPP DOES list it as a
# library-supported feature -- but mke2fs.c's narrower -O allowlist was simply never extended to cover
# it, so passing it positively is unconditionally rejected. Not needed anyway: lib/ext2fs/openfs.c's
# ext2fs_open2() unconditionally calls ext2fs_set_feature_shared_blocks(fs->super) itself whenever
# EXT2_FLAG_SHARE_DUP is set on open (openfs.c lines 494-502) -- i.e. whenever e2fsdroid is invoked
# with -s, which step 7 below always does -- so the bit gets set for us automatically at population
# time regardless of what mke2fs wrote at format time. Strip it from mke2fs's own -O string here and
# let e2fsdroid's -s flag set it instead.
OFEAT="$(echo "$FEATURES" | tr ' ' '\n' | grep -v '^shared_blocks$' | paste -sd, -)"
# mke2fs -t ext4 pulls in a much larger default feature set from /etc/mke2fs.conf's [fs_types]
# ext4 profile than just resize_inode/flex_bg -- has_journal, metadata_csum, metadata_csum_seed,
# 64bit and orphan_file are ALSO on by default and must be explicitly negated if the real image
# (per its own, just-parsed $FEATURES above) does not have them, or mke2fs rejects the combination
# outright ("Invalid filesystem option set") rather than silently keeping them.
for off in resize_inode flex_bg metadata_csum metadata_csum_seed 64bit has_journal quota project verity casefold stable_inodes; do
  case ",$FEATURES," in *",$off,"*) ;; *) OFEAT="$OFEAT,^$off" ;; esac
done
log "mke2fs -O string: $OFEAT"

log "== 3. generate the BaseFS map of the ORIGINAL image via 'e2fsdroid -D' (pure extraction: no -f, no -s, no android_configure flags; -e because system_a.img is a plain raw ext4 file, not Android-sparse -- e2fsdroid defaults to expecting sparse input otherwise)"
"$BIN/e2fsdroid_built" -e -D "$OUT/base_fs_original.txt" -a /system "$W/system_a_original.img" > "$OUT/basefs_extract.txt" 2>&1
BFS_RC=$?
log "e2fsdroid -D exit=$BFS_RC"
cat "$OUT/basefs_extract.txt" | tee -a "$OUT/log.txt"
BFS_LINES=$(wc -l < "$OUT/base_fs_original.txt" 2>/dev/null || echo 0)
log "base_fs_original.txt lines=$BFS_LINES (expect ~ number of regular files, header included)"
head -n 15 "$OUT/base_fs_original.txt" | tee -a "$OUT/log.txt"
if [ "$BFS_RC" -ne 0 ] || [ "$BFS_LINES" -lt 2 ]; then
  log "BaseFS extraction FAILED or produced an empty/near-empty map -- this falsifies the whole approach for this run, stopping before population"
  tar -czf "$HERE/e2fsdroid_out.tar.gz" -C "$HERE" e2fsdroid_out
  exit 1
fi

log "== 4. rdump the original image's full file tree (debugfs, same primitive already used by imgtest.py/system_delete_*.py)"
rm -rf "$W/tree_orig"; mkdir -p "$W/tree_orig"
debugfs -R "rdump / $W/tree_orig" "$W/system_a_original.img" > "$OUT/rdump.txt" 2>&1
RDUMP_FILES=$(find "$W/tree_orig" -type f | wc -l)
log "rdump exit observed via file count: files=$RDUMP_FILES"
tail -n 20 "$OUT/rdump.txt" | tee -a "$OUT/log.txt"

log "== 5. build the NEW tree: copy of tree_orig + htmlviewer replace (1 file) + 23 AdServices deletes"
rm -rf "$W/tree_new"; cp -a "$W/tree_orig" "$W/tree_new"
HTMLVIEWER_URL="https://github.com/tmrmambo/flame-rom-lab/releases/download/pilot-htmlviewer-1/HTMLViewer_patched.apk"
curl -fsSL --retry 3 -o "$W/htmlviewer_patched.apk" "$HTMLVIEWER_URL" || { log "HTMLViewer download FAILED"; exit 1; }
HV_DEST="$W/tree_new/priv-app/HTMLViewer/HTMLViewer.apk"
if [ ! -f "$HV_DEST" ]; then
  found=$(find "$W/tree_new" -iname 'HTMLViewer.apk' | head -n1)
  [ -n "$found" ] && HV_DEST="$found"
fi
if [ ! -f "$HV_DEST" ]; then log "htmlviewer target not found anywhere in tree_new -- stopping"; exit 1; fi
HV_REL="/${HV_DEST#$W/tree_new/}"
cp "$W/htmlviewer_patched.apk" "$HV_DEST"
log "htmlviewer replaced at tree-relative path $HV_REL (size now $(stat -c%s "$HV_DEST"))"
echo "$HV_REL" > "$OUT/htmlviewer_rel_path.txt"

REMOVE_MANIFEST="$HERE/analysis/repack_remove_manifest.tsv"
removed=0; removed_list="$OUT/removed_paths.txt"; : > "$removed_list"
missing=0
while IFS=$'\t' read -r part path; do
  case "$part" in ''|'#'*|partition) continue ;; esac
  [ "$part" = "system" ] || continue
  # system_delete_check.py already established empirically (2027-01-01, DECISIONS.md) that the
  # real on-disk prefix for these manifest rows is "/system" (23/23 hits with the prefix, 0/23
  # without) -- this image's own root literally contains a nested "system/" directory (confirmed
  # again just now: the BaseFS map's own paths came out as "/system/system/apex/..." once the
  # "-a /system" mountpoint is added back on top). Use the same resolved prefix here.
  target="$W/tree_new/system$path"
  rel_for_removed_list="/system$path"
  if [ -f "$target" ]; then
    rm -f "$target"
    removed=$((removed+1))
    echo "$rel_for_removed_list" >> "$removed_list"
  else
    log "REMOVE TARGET MISSING in tree_new: $rel_for_removed_list"
    missing=$((missing+1))
  fi
done < "$REMOVE_MANIFEST"
log "removed=$removed missing=$missing (expect removed=23 missing=0)"

log "== 6. mke2fs: empty ext4-featured shell with the REAL original image's own superblock parameters"
# -t ext2 (not ext4): mke2fs.conf's [fs_types] ext4 default profile injects its OWN feature string
# (has_journal,extent,huge_file,flex_bg,metadata_csum,metadata_csum_seed,64bit,dir_nlink,extra_isize,
# orphan_file) and validates THAT before our -O is even applied -- and this vendored e2fsprogs
# snapshot rejects that combination outright ("Invalid filesystem option set", confirmed by reading
# misc/mke2fs.c's edit_feature()/PRS(): the error prints the profile string, not our -O argument).
# -t ext2's mke2fs.conf profile is minimal and mke2fs explicitly skips the "is this fs_type defined"
# check for ext2, so this sidesteps the broken default entirely; every real feature we want is set
# explicitly via our own -O string below regardless of base type.
#
# -N "$INODE_COUNT" ADDED 2027-01-02: root cause of run 53263351331's real, reproducible corruption
# (e2fsck -fn: "WARNING: Filesystem still has errors" -- root-dir entries pointing at inodes in
# "group 0's unused inodes area", inode 2 (root) ref count wrong, only 5297/336264 blocks marked
# used in the new image's own bitmap despite the BaseFS map covering ~335242 blocks' worth of real
# file data). $INODE_COUNT was parsed from the real image back in step 2 but never actually passed
# to mke2fs -- without an explicit -N, mke2fs falls back to its own bytes-per-inode heuristic for a
# 1.3 GB ext2-profile filesystem, which computed 84128 inodes, NOT the original's real 4576. A
# different inode count changes the per-block-group inode table size and therefore the data-block
# start offset of every block group -- which breaks the core assumption the `-d <base_fs>` BaseFS
# map relies on (that block numbers recorded against the ORIGINAL image's geometry still mean the
# same physical location in the NEW image). e2fsdroid's basefs_allocator still wrote bytes to the
# old block numbers regardless, but those numbers now fall in different, geometry-shifted places
# relative to the bitmaps/inode tables mke2fs actually built -- hence real (not cosmetic) bitmap
# corruption. Passing -N pins the new filesystem to the SAME inode count as the original, so its
# geometry (block groups, inode table sizes, data start offsets) matches exactly, which the `-d`
# mechanism requires to be meaningful at all.
rm -f "$W/new_system_a.img"
"$BIN/mke2fs_built" -F -q -t ext2 -b "$BLOCK_SIZE" -I "$INODE_SIZE" -N "$INODE_COUNT" -L "/" -m 0 \
  -O "$OFEAT" \
  -U "$FS_UUID" \
  -E "hash_seed=$HASH_SEED" \
  "$W/new_system_a.img" "$BLOCK_COUNT" > "$OUT/mke2fs_run.txt" 2>&1
MKE2FS_RC=$?
log "mke2fs exit=$MKE2FS_RC"
cat "$OUT/mke2fs_run.txt" | tee -a "$OUT/log.txt"
if [ "$MKE2FS_RC" -ne 0 ] || [ ! -s "$W/new_system_a.img" ]; then
  log "mke2fs FAILED -- stopping before e2fsdroid population"
  tar -czf "$HERE/e2fsdroid_out.tar.gz" -C "$HERE" e2fsdroid_out
  exit 1
fi

log "== 7. e2fsdroid -s -d <base_fs_original.txt> -f tree_new -a /system: the actual test"
"$BIN/e2fsdroid_built" -e -s \
  -d "$OUT/base_fs_original.txt" \
  -a /system \
  -f "$W/tree_new" \
  "$W/new_system_a.img" > "$OUT/e2fsdroid_populate.txt" 2>&1
POP_RC=$?
log "e2fsdroid populate exit=$POP_RC"
cat "$OUT/e2fsdroid_populate.txt" | tee -a "$OUT/log.txt"
NEW_SIZE=$(stat -c%s "$W/new_system_a.img" 2>/dev/null || echo 0)
log "new_system_a.img size=$NEW_SIZE bytes (raw ext4, -e disables Android-sparse output so this is directly comparable to original's raw bytes)"

log "== 8. e2fsck -fn on the new image"
e2fsck -fn "$W/new_system_a.img" > "$OUT/e2fsck_new.txt" 2>&1
E2FSCK_RC=$?
log "e2fsck -fn exit=$E2FSCK_RC (0=clean)"
cat "$OUT/e2fsck_new.txt" | tee -a "$OUT/log.txt"

log "== 9. compare: sample unchanged files' physical block positions, original vs new; htmlviewer + AdServices status"
cp "$HERE/ci/e2fsdroid_compare.py" "$W/e2fsdroid_compare.py"
python3 "$W/e2fsdroid_compare.py" \
  "$W/system_a_original.img" "$W/new_system_a.img" "$W/tree_orig" \
  "$HV_REL" "$removed_list" \
  --orig-size "$ORIG_SIZE" --new-size "$NEW_SIZE" \
  --out "$OUT/compare_report.json" 2>&1 | tee "$OUT/compare.txt"
log "compare report written to compare_report.json (see compare.txt for the human-readable log above)"

log "== 10. FOLLOW-UP 2027-01-02: avbtool add_hashtree_footer on new_system_a.img -- same recipe ci/repack_job.sh uses (no FEC, see analysis/DECISIONS.md), so the size comparison against the debugfs route is FAIR (both outputs then carry an equivalent AVB hashtree footer)"
# Only meaningful if step 8's e2fsck was clean -- an AVB hashtree footer over a corrupt
# filesystem would be a real, computed digest, but over content nobody should trust.
cp "$W/new_system_a.img" "$W/new_system_a_prefooter.img"
PREFOOTER_SIZE=$(stat -c%s "$W/new_system_a.img")
python3 "$BIN/avbtool.py" add_hashtree_footer \
  --image "$W/new_system_a.img" \
  --partition_name system \
  --partition_size 0 \
  --hash_algorithm sha256 \
  --do_not_generate_fec \
  --do_not_append_vbmeta_image \
  --output_vbmeta_image "$OUT/system_new.vbmeta" \
  > "$OUT/avb_hashtree_new.txt" 2>&1
AVB_RC=$?
cat "$OUT/avb_hashtree_new.txt" | tee -a "$OUT/log.txt"
POSTFOOTER_SIZE=$(stat -c%s "$W/new_system_a.img" 2>/dev/null || echo "?")
log "avbtool add_hashtree_footer exit=$AVB_RC; new_system_a.img (e2fsck_clean=$([ "$E2FSCK_RC" -eq 0 ] && echo yes || echo no)) $PREFOOTER_SIZE -> $POSTFOOTER_SIZE bytes"
if [ "$AVB_RC" -eq 0 ]; then
  python3 "$BIN/avbtool.py" info_image --image "$OUT/system_new.vbmeta" > "$OUT/avb_info_new_descriptor.txt" 2>&1
  cat "$OUT/avb_info_new_descriptor.txt" | tee -a "$OUT/log.txt"
  NEW_ROOT_DIGEST=$(grep -m1 "Root Digest:" "$OUT/avb_info_new_descriptor.txt" | awk '{print $NF}')
  log "e2fsdroid route hashtree descriptor Root Digest: ${NEW_ROOT_DIGEST:-MISSING}"
  cat > "$OUT/size_comparison.txt" <<EOF
original system_a.img (stock, untouched, incl. Xiaomi's own hashtree+FEC+vbmeta+footer): $ORIG_SIZE bytes
e2fsdroid route, pre-footer (raw ext4 payload only, -e disables sparse):                 $PREFOOTER_SIZE bytes
e2fsdroid route, post avbtool add_hashtree_footer (--do_not_generate_fec, fair vs. debugfs): $POSTFOOTER_SIZE bytes
debugfs route (ci/repack_job.sh, same avbtool recipe, CI run 53133477708 / commit 6391c95d): 1388191744 bytes
  (recorded directly from that run's own log line: "add_hashtree_footer OK for system: parts/system_a.img
   (truncated to real data) grew 1377337344 -> 1388191744 bytes")
EOF
  cat "$OUT/size_comparison.txt" | tee -a "$OUT/log.txt"
else
  log "avbtool add_hashtree_footer FAILED on the e2fsdroid-rebuilt image -- see avb_hashtree_new.txt, size comparison cannot be completed fairly this run"
fi

log "== DONE =="
cp "$OUT/dumpe2fs_original.txt" "$OUT/" 2>/dev/null || true
tar -czf "$HERE/e2fsdroid_out.tar.gz" -C "$HERE" e2fsdroid_out
ls -la "$HERE/e2fsdroid_out.tar.gz"
