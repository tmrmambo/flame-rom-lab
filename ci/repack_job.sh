#!/usr/bin/env bash
# repack_job.sh <firmware_url>
#
# 2027-01-01: lpmake (super.img rebuild) and avbtool make_vbmeta_image (vbmeta/vbmeta_system) are now
# real, wired-in steps (see steps 6-10 below) -- this is no longer a pure scaffold for those two. See
# analysis/reports/firmware_repack/ci_repack_pipeline_design.md for the original design and
# analysis/DECISIONS.md's 2027-01-01 "lpmake/avbtool wired in for real" entry for what changed, what was
# verified locally first (avbtool CLI flags, confirmed against tools/avb/avbtool.py's own argparse source
# on DESKTOP-EEP8ODE before being trusted in this script). FEC is deliberately skipped for every
# partition, --do_not_generate_fec, because the external `fec` binary is not fetched by setup_tools.sh
# and is not required for a disabled-verification image.
#
# 2027-01-01 (later the same day): system (ext4)'s hashtree gap closed for real -- see steps 2b/4g/4h/4i
# below and analysis/DECISIONS.md's follow-up entry of the same name. system_a.img's real ext4-data /
# stale-stock-hashtree boundary is read fresh from THIS run's own avbtool info_image output (not
# hardcoded), cross-checked against the previously-recorded 1377337344-byte figure, then the image is
# explicitly truncated to that boundary before avbtool computes a brand-new real hashtree over it.
#
# 2027-01-02: system (ext4)'s edit mechanism SWITCHED from debugfs surgery to a full e2fsdroid
# -d <base_fs> rebuild -- see the new step 4d/4e below and analysis/DECISIONS.md's 2027-01-02
# FOLLOW-UP for the fair (AVB-hashtree-footer-parity) comparison that motivated it. Not a space
# win; switched for correctness (e2fsck -fn comes out fully clean, unlike the debugfs route's one
# persistent htmlviewer i_size finding) now that the mke2fs/e2fsdroid toolchain's build-time cost
# is eliminated (cached as a GitHub Release asset, ci/e2fsdroid_build_job.sh).
#
# Scope unchanged from the prior scaffold: EROFS-only milestone (product/system_ext/mi_ext) + vendor
# (one removal) + system (ext4, htmlviewer write-back + AdServices delete); system_dlkm/odm/vendor_dlkm
# and every other unmodified dynamic partition are carried through byte-identical.
#
# Needs analysis/repack_manifest.tsv to have real source_url values before step 4 can inject anything --
# see design doc "Open items" item 1. If nothing is injected this job still stops early (see step 4) --
# it will not silently produce a broken image.
set -uo pipefail
URL="${1:?firmware url required}"
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
W="$HOME/work"; mkdir -p "$W"; cd "$W"
OUT="$HERE/repack_out"; mkdir -p "$OUT"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$OUT/log.txt"; }

TOUCHED_PARTS="product system_ext mi_ext vendor system"   # EROFS milestone (product/system_ext/mi_ext) + vendor (one removal) + system (ext4, see below).
# vendor added 2026-12-25 for exactly one removal: the mi_thermald native daemon binary + its init.rc
# service stanza (analysis/reports/perf_cleanup/mi_thermald_full_function_inventory.md,
# PERF_BASELINE_DRAFT.md section 7.A.6). Confirmed EROFS from real extracted evidence, not assumed from
# the design doc summary (analysis/DECISIONS.md: "product / system_ext / mi_ext / vendor / odm are EROFS
# (lz4 0padding, 4K blocks)", sourced from the apks job's `file -b` image_facts dump).
#
# system added 2027-01-01 for: (a) the com.android.htmlviewer dex patch write-back and (b) the
# DELETE-GUARDED com.google.android.adservices APEX removal (23 files, analysis/
# repack_remove_manifest.tsv rows 30-52) -- both now applied via step 4d/4e's e2fsdroid tree
# rebuild (2027-01-02), not the original debugfs surgery. system_a.img is ext4 + shared_blocks,
# NOT EROFS -- it is deliberately EXCLUDED from the generic "extract with fsck.erofs / rebuild
# with mkfs.erofs" loops below (steps 3 and 5 both skip it explicitly). A real `mount -o loop,rw`
# alternative was tried and tested first (2027-01-01, ci/mount_rw_test.sh, CI runs 53114736906 and
# 53115730391) and FAILED outright on both attempts (`mount -o loop,rw` AND a manual losetup+mount
# retry, both exit 32 "wrong fs type, bad option, bad superblock") -- consistent with upstream
# reports that EXT4_FEATURE_RO_COMPAT_SHARED_BLOCKS has never had kernel write support (it is a
# build-time-only, permanently-read-only-by-design ext4 feature), not a permissions or
# CI-environment quirk. See analysis/DECISIONS.md 2027-01-01 entry for that evidence, and the
# 2027-01-02 FOLLOW-UP for why the in-place-edit route (debugfs) was replaced by a rebuild route
# (e2fsdroid) rather than trying harder to make in-place writes work.
#
# All 8 *_a logical partitions in group qti_dynamic_partitions_a (per bundle/meta/lpdump.txt /
# lpdump_original.txt): odm, product, system, system_dlkm, system_ext, vendor, vendor_dlkm, mi_ext.
ALL_PARTS_A="odm product system system_dlkm system_ext vendor vendor_dlkm mi_ext"

log "== 1. download + extract super.img"
aria2c -x16 -s16 -k8M --file-allocation=none --summary-interval=0 --console-log-level=warn -o fw.tgz "$URL" \
  || { log "DOWNLOAD FAILED"; exit 1; }
tar -xzf fw.tgz --strip-components=1 --wildcards '*/images/super.img' && rm -f fw.tgz

log "== 2. super: sparse -> raw -> lpunpack (same as extract.sh/prep_mount.sh)"
if file images/super.img | grep -qi sparse; then
  simg2img images/super.img super.raw || { log "simg2img FAILED"; exit 1; }
else
  mv images/super.img super.raw
fi
lpdumps super.raw > "$OUT/lpdump_original.txt" 2>&1
mkdir -p parts; lpunpack super.raw parts > "$OUT/lpunpack.txt" 2>&1
log "lpunpack exit=$?"

log "== 2b. system (ext4): read THIS run's own real AVB footer from the freshly-lpunpacked, pre-edit parts/system_a.img"
# Not a hardcoded constant: avbtool itself parses the stock AvbFooter (magic 'AVBf' at image_size-64,
# tools/avb/avbtool.py AvbFooter class, confirmed by reading the source on DESKTOP-EEP8ODE before this
# was trusted) that Xiaomi's own build already appended after system_a.img's real ext4 data, every time
# this job runs, against whatever firmware_url was actually passed -- so this is re-derived fresh each
# run, not copied from analysis/DECISIONS.md's prior write-up (bundle/avb/system_a.txt /
# vbmeta_system.txt, both pre-existing avbtool dumps against an earlier pull of the same firmware
# version). Must run BEFORE steps 4d/4e touch the image, while the footer is still guaranteed untouched.
python3 "$BIN/avbtool.py" info_image --image parts/system_a.img > "$OUT/avb_info_system_a_stock.txt" 2>&1
SYSTEM_ORIG_SIZE=$(grep -m1 "Original image size:" "$OUT/avb_info_system_a_stock.txt" | grep -oE '[0-9]+')
SYSTEM_TOTAL_SIZE_STOCK=$(stat -c %s parts/system_a.img)
if [ -z "${SYSTEM_ORIG_SIZE:-}" ]; then
  log "parts/system_a.img (this run's real stock pull) has NO parseable AVB footer -- cannot establish the real ext4-data/stale-hashtree boundary safely, stopping before any system-partition edit happens"
  exit 1
fi
log "system_a.img stock facts (THIS run, pre-edit): total size $SYSTEM_TOTAL_SIZE_STOCK bytes, AVB footer 'Original image size' (= real ext4 filesystem data boundary; everything after it is Xiaomi's stock hashtree+FEC+vbmeta+footer) = $SYSTEM_ORIG_SIZE bytes"
if [ "$SYSTEM_ORIG_SIZE" != "1377337344" ]; then
  log "UNEXPECTED: this run's real system_a.img boundary ($SYSTEM_ORIG_SIZE bytes) does not match analysis/DECISIONS.md's previously-recorded figure (1377337344 bytes, from bundle/avb/system_a.txt and vbmeta_system.txt's 'system' descriptor) -- the firmware build may have changed since that evidence was captured, stopping rather than trusting a stale assumption"
  exit 1
fi
log "confirmed: this run's real boundary matches the previously-recorded analysis/DECISIONS.md figure exactly (1377337344 bytes)"

log "== 3. extract the touched EROFS partitions to trees (no mount needed)"
mkdir -p extract
for p in $TOUCHED_PARTS; do
  if [ "$p" = "system" ]; then
    log "skipping extract for system: it is ext4+shared_blocks, not EROFS -- handled directly on parts/system_a.img by steps 4d/4e"
    continue
  fi
  img="parts/${p}_a.img"
  if [ ! -s "$img" ]; then log "MISSING $img"; continue; fi
  if ! file -b "$img" | grep -q EROFS; then log "UNEXPECTED: $p is not EROFS ($(file -b "$img")) -- design assumption broken, stopping"; exit 1; fi
  rm -rf "extract/$p"; mkdir -p "extract/$p"
  fsck.erofs --extract="extract/$p" "$img" > "$OUT/extract_${p}.txt" 2>&1
  log "extracted $p: $(find "extract/$p" -type f | wc -l) files"
done

log "== 4. inject finished APKs per analysis/repack_manifest.tsv"
MANIFEST="$HERE/analysis/repack_manifest.tsv"
injected=0; skipped_todo=0; missing_target=0
while IFS=$'\t' read -r part path url; do
  case "$part" in ''|'#'*|partition) continue ;; esac
  dest="extract/$part$path"
  if [ ! -f "$dest" ]; then log "TARGET MISSING in tree: $part$path"; missing_target=$((missing_target+1)); continue; fi
  if [ -z "${url:-}" ] || [ "$url" = "TODO" ]; then
    skipped_todo=$((skipped_todo+1)); continue
  fi
  tmp="$(mktemp)"
  if curl -fsSL --retry 3 -o "$tmp" "$url"; then
    chmod --reference="$dest" "$tmp" 2>/dev/null
    cp -p "$tmp" "$dest"
    log "injected $part$path <- $url"
    injected=$((injected+1))
    # fs-verity sidecar cleanup: mkfs.erofs has no fs-verity support and the EROFS kernel driver
    # doesn't implement fs-verity either (see analysis/DECISIONS.md 2027-01-01 "fsv_meta" follow-up),
    # so these .fsv_meta files are unread build leftovers -- but an old sidecar sitting next to a file
    # we just replaced is stale and misleading, so drop it if present. Only touches files this project
    # actually changed; the other ~1045 untouched .fsv_meta siblings are left exactly as they were.
    fsv="$(dirname "$dest")/$(basename "$dest").fsv_meta"
    if [ -f "$fsv" ]; then
      rm -f "$fsv"
      log "removed stale sidecar $part$path.fsv_meta (fs-verity unsupported by mkfs.erofs/EROFS driver, see DECISIONS.md)"
    fi
  else
    log "FETCH FAILED $part$path <- $url"
  fi
  rm -f "$tmp"
done < "$MANIFEST"
log "injected=$injected skipped_todo=$skipped_todo missing_target=$missing_target"

if [ "$injected" -eq 0 ]; then
  log "NOTHING INJECTED (repack_manifest.tsv has no resolved source_url yet) -- stopping before rebuild."
  log "This is expected until the APK-distribution open item in the design doc is resolved."
  tar -czf "$HERE/repack_out.tar.gz" -C "$HERE" repack_out
  exit 0
fi

log "== 4b. remove packages per analysis/repack_remove_manifest.tsv (DELETE-verdict entries, action_list.json)"
# Separate manifest, not a 4th column on repack_manifest.tsv's replace rows: replace rows always have a
# source_url and remove rows never do, so a shared format would just grow a column that's N/A on every
# row of one kind or the other. Keeping repack_manifest.tsv's existing 3-column replace-only parsing loop
# untouched (above) and giving removals their own 2-column file + loop is the smaller, auditable diff.
# Every row here must exist in the extracted tree -- a listed DELETE target that is NOT found means the
# DELETE list (built from analysis/action_list.json) and the real device tree have diverged, which needs
# a human to look at, not a script that silently shrugs and moves on. Fail loudly, do not skip.
REMOVE_MANIFEST="$HERE/analysis/repack_remove_manifest.tsv"
removed=0
while IFS=$'\t' read -r part path; do
  case "$part" in ''|'#'*|partition) continue ;; esac
  if [ "$part" = "system" ]; then
    log "deferring system-partition remove row ($part$path) to step 4d/4e (e2fsdroid rebuild's own tree-edit loop, not an extracted-tree rm -f)"
    continue
  fi
  target="extract/$part$path"
  if [ ! -f "$target" ]; then
    log "REMOVE TARGET MISSING in tree: $part$path -- DELETE list vs. real tree have diverged, needs human review"
    exit 1
  fi
  rm -f "$target"
  log "removed $part$path"
  removed=$((removed+1))
  # Same fs-verity sidecar cleanup as the injection loop above: if this deleted file had a
  # .fsv_meta sibling, it now points at nothing meaningful -- remove it too rather than leave a
  # dangling, mismatched sidecar for a file that no longer exists in the tree.
  fsv="$(dirname "$target")/$(basename "$target").fsv_meta"
  if [ -f "$fsv" ]; then
    rm -f "$fsv"
    log "removed stale sidecar $part$path.fsv_meta (file deleted, fs-verity unsupported anyway)"
  fi
done < "$REMOVE_MANIFEST"
log "removed=$removed"

log "== 4c. vendor/etc/init/init.mi_thermald.rc: drop the mi_thermald service stanza only"
# Text edit, not a file replace/removal -- the mi_thermald binary (removed in 4b above) must not stay
# referenced by a service declaration that now points at a deleted file. This touches ONLY the one
# named file and ONLY the one named "service mi_thermald ..." stanza (that block plus its class/user/
# group/seclabel lines); every other trigger in the file (on fs / on post-fs-data / on boot / on
# property:sys.boot_completed=1 / on charger -- all pre-existing, unrelated to this edit except that
# some of them also call `start`/`stop mi_thermald`) is left byte-for-byte alone, per design doc scope.
# Those leftover start/stop calls referencing a now-nonexistent service are themselves out of scope for
# this change (Android init logs "could not find service" and continues -- noisy, not unsafe); revisiting
# them is a separate decision, not bundled into this mechanical removal.
RC="extract/vendor/etc/init/init.mi_thermald.rc"
if [ -f "$RC" ]; then
  python3 - "$RC" <<'PYEOF'
import re, sys
path = sys.argv[1]
text = open(path, encoding="utf-8").read()
# Match exactly the "service mi_thermald ..." stanza: the "service mi_thermald" line plus every
# indented line directly under it (class/user/group/seclabel/etc.), stopping at the next top-level
# ("on ...", "service ...", or blank-then-dedent) line or end of file.
pattern = re.compile(r"^service mi_thermald\b.*\n(?:^[ \t]+\S.*\n?)*", re.MULTILINE)
new_text, n = pattern.subn(
    lambda m: "".join("# REMOVED (mi_thermald decommission, 2026-12-25): " + l if l.strip() else l
                       for l in m.group(0).splitlines(keepends=True)),
    text,
)
if n != 1:
    print(f"EXPECTED exactly 1 'service mi_thermald' stanza, found {n} -- aborting edit", file=sys.stderr)
    sys.exit(1)
open(path, "w", encoding="utf-8").write(new_text)
print("commented out 1 service stanza in", path)
PYEOF
  [ $? -eq 0 ] || { log "init.rc service-stanza edit FAILED"; exit 1; }
  log "edited $RC: service mi_thermald stanza commented out"
else
  log "$RC not present in extracted vendor tree -- expected file missing, stopping"
  exit 1
fi

# PRODUCTION SWITCH 2027-01-02 (see analysis/DECISIONS.md FOLLOW-UP of the same date): steps
# 4d/4e's debugfs surgery (in-place htmlviewer block-overwrite + in-place AdServices debugfs rm)
# are REPLACED by a full e2fsdroid -d <base_fs> rebuild of system_a.img, validated standalone
# across ci/e2fsdroid_job.sh runs 53264294064 (clean e2fsck, 40/40 unchanged-file block-position
# match) and 53272882933 (same, plus the AVB-hashtree-footer parity check this switch relies on).
# Rationale, stated plainly: NOT a real space win (see DECISIONS.md -- once both routes carry an
# equivalent AVB hashtree footer the sizes are byte-identical, because hashtree size is a
# function of block count, not content). The reason to switch is correctness/robustness: this
# route's e2fsck -fn comes out FULLY clean (exit 0), unlike the debugfs route's one persistent,
# already-documented, non-fatal finding (htmlviewer's inode i_size left pointing past EOF by the
# raw block-overwrite method, "Inode 3934, i_size is ... should be ...", present every debugfs
# run since 2026-12-03); it also means a genuine, fresh ext4 filesystem rather than a hand-edited
# one, with no on-disk block-sharing bookkeeping left for later edits to reason about by hand. The
# 2026-12-03/2027-01-01 objection to a from-scratch rebuild (no real Xiaomi BaseFS map exists) is
# moot here because the BaseFS map is generated fresh, every run, from THIS run's own just-pulled
# pre-edit parts/system_a.img (which this project fully owns) -- not from any lost Xiaomi map.
log "== 4d/4e. system (ext4): full rebuild via e2fsdroid -d <base_fs> (replaces debugfs surgery)"
log "-- 4d/4e.0: get mke2fs/e2fsdroid -- prebuilt GitHub Release first, source build as fallback (ci/e2fsdroid_build_job.sh)"
REL_TAG="e2fsdroid-prebuilt-2027-01-02"
REL_BASE="https://github.com/tmrmambo/flame-rom-lab/releases/download/$REL_TAG"
FETCH_OK=0
if curl -fsSL --retry 3 -o "$BIN/e2fsdroid_built" "$REL_BASE/e2fsdroid_built" \
   && curl -fsSL --retry 3 -o "$BIN/mke2fs_built" "$REL_BASE/mke2fs_built" \
   && chmod +x "$BIN/e2fsdroid_built" "$BIN/mke2fs_built" \
   && "$BIN/mke2fs_built" -V > "$OUT/mke2fs_version.txt" 2>&1; then
  FETCH_OK=1
  log "downloaded prebuilt mke2fs/e2fsdroid from GitHub Release '$REL_TAG'"
else
  log "prebuilt download/verify from '$REL_TAG' FAILED -- building from source (LonelyFool/e2fsdroid_and_mke2fs)"
fi
if [ "$FETCH_OK" -ne 1 ]; then
  sudo apt-get update -qq
  sudo apt-get install -y -qq clang zlib1g-dev android-sdk-libsparse-utils 2>&1 | tail -n 5
  for pkg in libsepol-dev libsepol2-dev libsepol1-dev; do
    if sudo apt-get install -y -qq "$pkg" 2>>"$OUT/apt_sepol.txt"; then break; fi
  done
  git clone --depth 1 https://github.com/LonelyFool/e2fsdroid_and_mke2fs.git "$W/e2fsdroid_src" > "$OUT/e2fsdroid_clone.txt" 2>&1 \
    || { log "e2fsdroid_and_mke2fs clone FAILED -- stopping"; exit 1; }
  sed -i 's#-I/2/include#-I../../../include#' "$W/e2fsdroid_src/make.sh"
  sed -i '1i #include <mutex>' "$W/e2fsdroid_src/liblog/logger_write.cpp"
  sed -i 's/extern pid_t gettid();/\/\/ removed: glibc >= 2.30 unistd.h already declares gettid() with __THROW, conflicting otherwise/' \
    "$W/e2fsdroid_src/include/cutils/threads.h"
  SYS_LIBZ=$(find /usr/lib /usr/lib/x86_64-linux-gnu -name 'libz.a' 2>/dev/null | head -n1)
  [ -n "$SYS_LIBZ" ] && cp "$SYS_LIBZ" "$W/e2fsdroid_src/zlib/libz.a"
  ( cd "$W/e2fsdroid_src" && bash make.sh ) > "$OUT/e2fsdroid_build.txt" 2>&1
  E2FSDROID_BIN="$W/e2fsdroid_src/e2fsprogs/contrib/android/e2fsdroid"
  MKE2FS_BIN="$W/e2fsdroid_src/e2fsprogs/misc/mke2fs"
  if [ ! -x "$E2FSDROID_BIN" ] || [ ! -x "$MKE2FS_BIN" ]; then
    log "source build FAILED -- see $OUT/e2fsdroid_build.txt, stopping"; tail -n 60 "$OUT/e2fsdroid_build.txt"; exit 1
  fi
  cp "$E2FSDROID_BIN" "$BIN/e2fsdroid_built"; cp "$MKE2FS_BIN" "$BIN/mke2fs_built"
fi

log "-- 4d/4e.1: real superblock parameters of THIS run's stock (pre-edit) parts/system_a.img"
dumpe2fs -h parts/system_a.img > "$OUT/dumpe2fs_system_stock.txt" 2>&1
SYS_BLOCK_SIZE=$(awk -F': +' '/^Block size:/{print $2}' "$OUT/dumpe2fs_system_stock.txt")
SYS_BLOCK_COUNT=$(awk -F': +' '/^Block count:/{print $2}' "$OUT/dumpe2fs_system_stock.txt")
SYS_INODE_COUNT=$(awk -F': +' '/^Inode count:/{print $2}' "$OUT/dumpe2fs_system_stock.txt")
SYS_INODE_SIZE=$(awk -F': +' '/^Inode size:/{print $2}' "$OUT/dumpe2fs_system_stock.txt")
SYS_FS_UUID=$(awk -F': +' '/^Filesystem UUID:/{print $2}' "$OUT/dumpe2fs_system_stock.txt")
SYS_HASH_SEED=$(awk -F': +' '/^Directory Hash Seed:/{print $2}' "$OUT/dumpe2fs_system_stock.txt")
SYS_FEATURES=$(awk -F': +' '/^Filesystem features:/{print $2}' "$OUT/dumpe2fs_system_stock.txt")
log "parsed: block_size=$SYS_BLOCK_SIZE block_count=$SYS_BLOCK_COUNT inode_count=$SYS_INODE_COUNT inode_size=$SYS_INODE_SIZE uuid=$SYS_FS_UUID"
if [ "$((SYS_BLOCK_COUNT * SYS_BLOCK_SIZE))" != "$SYSTEM_ORIG_SIZE" ]; then
  log "UNEXPECTED: block_count*block_size ($((SYS_BLOCK_COUNT * SYS_BLOCK_SIZE))) != step 2b's AVB-footer-derived boundary ($SYSTEM_ORIG_SIZE) -- stopping rather than trust a mismatched geometry"
  exit 1
fi
# Same -O feature-string derivation ci/e2fsdroid_job.sh already validated (shared_blocks excluded
# from mke2fs's own -O allowlist -- set automatically by e2fsdroid -s instead; every ext4-profile
# default mke2fs would otherwise turn on that this real image does not have is explicitly negated).
SYS_OFEAT="$(echo "$SYS_FEATURES" | tr ' ' '\n' | grep -v '^shared_blocks$' | paste -sd, -)"
for off in resize_inode flex_bg metadata_csum metadata_csum_seed 64bit has_journal quota project verity casefold stable_inodes; do
  case ",$SYS_FEATURES," in *",$off,"*) ;; *) SYS_OFEAT="$SYS_OFEAT,^$off" ;; esac
done
log "mke2fs -O string: $SYS_OFEAT"

log "-- 4d/4e.2: BaseFS map of THIS run's own stock system_a.img (e2fsdroid -D) + rdump its tree"
"$BIN/e2fsdroid_built" -e -D "$OUT/system_base_fs.txt" -a /system parts/system_a.img > "$OUT/system_basefs_extract.txt" 2>&1
BFS_RC=$?; BFS_LINES=$(wc -l < "$OUT/system_base_fs.txt" 2>/dev/null || echo 0)
log "e2fsdroid -D exit=$BFS_RC, base_fs lines=$BFS_LINES"
if [ "$BFS_RC" -ne 0 ] || [ "$BFS_LINES" -lt 2 ]; then
  log "BaseFS extraction FAILED or empty -- stopping before any system rebuild"; exit 1
fi
rm -rf "$W/system_tree_orig"; mkdir -p "$W/system_tree_orig"
debugfs -R "rdump / $W/system_tree_orig" parts/system_a.img > "$OUT/system_rdump.txt" 2>&1
log "rdump: $(find "$W/system_tree_orig" -type f | wc -l) files"

log "-- 4d/4e.3: build the edited tree (copy + htmlviewer replace + 23 AdServices removes)"
rm -rf "$W/system_tree_new"; cp -a "$W/system_tree_orig" "$W/system_tree_new"
HTMLVIEWER_URL="https://github.com/tmrmambo/flame-rom-lab/releases/download/pilot-htmlviewer-1/HTMLViewer_patched.apk"
curl -fsSL --retry 3 -o "$W/htmlviewer_patched.apk" "$HTMLVIEWER_URL" || { log "HTMLViewer download FAILED"; exit 1; }
HV_DEST="$W/system_tree_new/priv-app/HTMLViewer/HTMLViewer.apk"
if [ ! -f "$HV_DEST" ]; then
  # rdump's root dump carries a nested "system/" directory (the -a /system mountpoint baked into
  # the image's own layout, same as ci/e2fsdroid_job.sh's step 5 already found/handles) -- fall
  # back to a real filesystem search rather than assume the top-level path.
  found=$(find "$W/system_tree_new" -iname 'HTMLViewer.apk' | head -n1)
  [ -n "$found" ] && HV_DEST="$found"
fi
[ -f "$HV_DEST" ] || { log "htmlviewer target not found anywhere in system_tree_new -- stopping"; exit 1; }
log "htmlviewer target resolved to: ${HV_DEST#$W/system_tree_new/}"
cp "$W/htmlviewer_patched.apk" "$HV_DEST"
log "htmlviewer replaced (size now $(stat -c%s "$HV_DEST"))"
sys_removed=0; sys_missing=0
while IFS=$'\t' read -r part path; do
  case "$part" in ''|'#'*|partition) continue ;; esac
  [ "$part" = "system" ] || continue
  target="$W/system_tree_new/system$path"
  if [ -f "$target" ]; then rm -f "$target"; sys_removed=$((sys_removed+1));
  else log "REMOVE TARGET MISSING: /system$path"; sys_missing=$((sys_missing+1)); fi
done < "$REMOVE_MANIFEST"
log "AdServices removals: removed=$sys_removed missing=$sys_missing (expect removed=23 missing=0)"
if [ "$sys_missing" -ne 0 ]; then log "one or more AdServices remove targets missing -- stopping"; exit 1; fi

log "-- 4d/4e.4: mke2fs (real params, -N pinned) + e2fsdroid -s -d <base_fs> populate"
rm -f "$W/system_a_rebuilt.img"
"$BIN/mke2fs_built" -F -q -t ext2 -b "$SYS_BLOCK_SIZE" -I "$SYS_INODE_SIZE" -N "$SYS_INODE_COUNT" -L "/" -m 0 \
  -O "$SYS_OFEAT" -U "$SYS_FS_UUID" -E "hash_seed=$SYS_HASH_SEED" \
  "$W/system_a_rebuilt.img" "$SYS_BLOCK_COUNT" > "$OUT/mke2fs_system_run.txt" 2>&1
[ $? -eq 0 ] && [ -s "$W/system_a_rebuilt.img" ] || { log "mke2fs FAILED -- see $OUT/mke2fs_system_run.txt, stopping"; exit 1; }
"$BIN/e2fsdroid_built" -e -s -d "$OUT/system_base_fs.txt" -a /system -f "$W/system_tree_new" \
  "$W/system_a_rebuilt.img" > "$OUT/e2fsdroid_system_populate.txt" 2>&1
[ $? -eq 0 ] || { log "e2fsdroid populate FAILED -- see $OUT/e2fsdroid_system_populate.txt, stopping"; exit 1; }
REBUILT_SIZE=$(stat -c%s "$W/system_a_rebuilt.img")
log "rebuilt system_a.img size=$REBUILT_SIZE bytes (expect == $SYSTEM_ORIG_SIZE)"
if [ "$REBUILT_SIZE" != "$SYSTEM_ORIG_SIZE" ]; then
  log "UNEXPECTED: rebuilt image size ($REBUILT_SIZE) != the confirmed ext4-data boundary ($SYSTEM_ORIG_SIZE) -- stopping rather than ship a wrongly-sized image"
  exit 1
fi

log "-- 4d/4e.5: e2fsck -fn hard gate -- must be fully clean (exit 0), this is a freshly-built filesystem so there is no 'before' to diff against"
e2fsck -fn "$W/system_a_rebuilt.img" > "$OUT/e2fsck_system_rebuilt.txt" 2>&1
E2FSCK_SYS_RC=$?
cat "$OUT/e2fsck_system_rebuilt.txt" | tee -a "$OUT/log.txt"
if [ "$E2FSCK_SYS_RC" -ne 0 ]; then
  log "e2fsck -fn on the rebuilt system_a.img is NOT clean (exit=$E2FSCK_SYS_RC) -- stopping before lpmake, do not ship a corrupt filesystem"
  exit 1
fi
log "e2fsck -fn clean (exit 0) -- rebuilt system_a.img passes the hard gate"
cp parts/system_a.img "$W/system_a_stock_reference.img"   # keep the pre-rebuild stock copy for reference/debugging
cp "$W/system_a_rebuilt.img" parts/system_a.img
log "parts/system_a.img replaced with the e2fsdroid rebuild (htmlviewer + 23 AdServices removes applied)"

log "== 4g. system (ext4): size already == the real ext4-data boundary (no truncation needed -- e2fsdroid's rebuild has no stale stock hashtree+FEC tail to drop)"
SYSTEM_TOTAL_SIZE_AFTER_EDITS=$(stat -c %s parts/system_a.img)
if [ "$SYSTEM_TOTAL_SIZE_AFTER_EDITS" != "$SYSTEM_ORIG_SIZE" ]; then
  log "UNEXPECTED: parts/system_a.img size ($SYSTEM_TOTAL_SIZE_AFTER_EDITS) != SYSTEM_ORIG_SIZE ($SYSTEM_ORIG_SIZE) -- stopping"
  exit 1
fi
log "confirmed: parts/system_a.img is exactly $SYSTEM_TOTAL_SIZE_AFTER_EDITS bytes (the real ext4-data boundary) -- ready for avbtool add_hashtree_footer"

log "== 4h. system (ext4): avbtool add_hashtree_footer on the truncated (real-data-only) image -- same recipe as step 7's product/system_ext/mi_ext/vendor, partition_size 0"
AVB_DESC="$W/avb_desc"; mkdir -p "$AVB_DESC"
size_before=$(stat -c %s parts/system_a.img)
python3 "$BIN/avbtool.py" add_hashtree_footer \
  --image parts/system_a.img \
  --partition_name system \
  --partition_size 0 \
  --hash_algorithm sha256 \
  --do_not_generate_fec \
  --do_not_append_vbmeta_image \
  --output_vbmeta_image "$AVB_DESC/system.vbmeta" \
  > "$OUT/avb_hashtree_system.txt" 2>&1
rc=$?
size_after=$(stat -c %s parts/system_a.img 2>/dev/null || echo "?")
if [ "$rc" -ne 0 ]; then
  log "avbtool add_hashtree_footer FAILED for system (exit=$rc) -- see $OUT/avb_hashtree_system.txt, stopping before lpmake"
  exit 1
fi
log "add_hashtree_footer OK for system: parts/system_a.img (truncated to real data) grew $size_before -> $size_after bytes, descriptor $AVB_DESC/system.vbmeta"

log "== 4i. system (ext4): read back the new descriptor (avbtool info_image) and sanity-check its fields against stock's own recorded values"
python3 "$BIN/avbtool.py" info_image --image "$AVB_DESC/system.vbmeta" > "$OUT/avb_info_system_new_descriptor.txt" 2>&1
NEW_IMAGE_SIZE=$(grep -m1 "Image Size:" "$OUT/avb_info_system_new_descriptor.txt" | grep -oE '[0-9]+')
NEW_DATA_BS=$(grep -m1 "Data Block Size:" "$OUT/avb_info_system_new_descriptor.txt" | grep -oE '[0-9]+')
NEW_HASH_BS=$(grep -m1 "Hash Block Size:" "$OUT/avb_info_system_new_descriptor.txt" | grep -oE '[0-9]+')
NEW_ROOT_DIGEST=$(grep -m1 "Root Digest:" "$OUT/avb_info_system_new_descriptor.txt" | awk '{print $NF}')
log "new system descriptor: Image Size=$NEW_IMAGE_SIZE Data Block Size=$NEW_DATA_BS Hash Block Size=$NEW_HASH_BS Root Digest=$NEW_ROOT_DIGEST (stock's own recorded values, for comparison: Image Size=$SYSTEM_ORIG_SIZE, Data Block Size=4096, Hash Block Size=4096, Hash Algorithm=sha256)"
if [ "$NEW_IMAGE_SIZE" != "$SYSTEM_ORIG_SIZE" ] || [ "$NEW_DATA_BS" != "4096" ] || [ "$NEW_HASH_BS" != "4096" ] || [ -z "${NEW_ROOT_DIGEST:-}" ]; then
  log "MISMATCH between the new system descriptor's fields and stock's recorded fields (or no real root digest) -- stopping, not shipping a descriptor that does not match the verified boundary"
  exit 1
fi
log "new system hashtree descriptor's Image Size/Data Block Size/Hash Block Size all match stock's own recorded fields, and a real Root Digest is present -- boundary and descriptor both confirmed consistent"

log "== 4j. system (ext4): independent self-check of the new hash tree with veritysetup (best-effort, does not gate the build)"
# Not 'avbtool itself says it is fine' -- veritysetup is dm-verity's own separate userspace tool
# (cryptsetup-bin package); avbtool's hashtree format (dm-verity version 1, sha256, salted) is the same
# on-disk format the kernel dm-verity target and veritysetup both read, so a clean 'veritysetup verify'
# is a genuinely independent re-walk of the tree against the root digest, not avbtool re-checking its
# own output. Marked best-effort / non-gating: it depends on cryptsetup-bin installing successfully and
# the dm-verity kernel module being usable on this specific ubuntu-latest runner, neither of which is
# part of this project's already-approved tool list (ci/setup_tools.sh) or guaranteed here.
VERITY_OUT="$OUT/verity_selfcheck_system.txt"
: > "$VERITY_OUT"
if sudo apt-get install -y -qq cryptsetup-bin >> "$VERITY_OUT" 2>&1 && command -v veritysetup >/dev/null 2>&1; then
  NEW_SALT=$(grep -m1 "Salt:" "$OUT/avb_info_system_new_descriptor.txt" | awk '{print $NF}')
  sudo veritysetup verify parts/system_a.img parts/system_a.img "$NEW_ROOT_DIGEST" \
    --hash-offset="$NEW_IMAGE_SIZE" --data-block-size=4096 --hash-block-size=4096 \
    --data-blocks=$((NEW_IMAGE_SIZE / 4096)) --salt="$NEW_SALT" --hash=sha256 \
    >> "$VERITY_OUT" 2>&1
  VERITY_RC=$?
  log "veritysetup verify exit=$VERITY_RC (0 = tree independently confirmed internally consistent and matching the root digest; see $VERITY_OUT) -- best-effort, does not gate the build either way"
else
  log "veritysetup unavailable on this runner (cryptsetup-bin install failed or binary missing) -- skipped, best-effort only, see $VERITY_OUT"
fi

log "== 4f. product/etc/build.prop: persist.sys.computility.cpulevel/gpulevel 1 -> 5 (OWNER-APPROVED 2026-12-24)"
# Scope decided precisely from analysis/PERF_BASELINE_DRAFT.md (read in full for this task, 2027-01-01):
# that document's own section 5 table marks EXACTLY ONE row "OWNER 2026-12-24 已拍板执行" (row 6,
# persist.sys.computility.cpulevel/gpulevel 1->5) -- confirmed NON-throttling (2.6节: consumed by
# ComputilityLevelUtils.java/SchedBoostService.java as an animation/UI-effect/boost-duration tier, not
# a CPU/GPU frequency cap; no code path found that limits max frequency) and explicitly flagged in that
# same row as waiting only on "the repack pipeline existing" to land -- which is what this step does.
# Every OTHER candidate this document's own TODO-placeholder comment used to name is deliberately NOT
# touched here, because PERF_BASELINE_DRAFT.md's own intro to that table states plainly "以上全部方案
#均为候选...本次任务未执行" (all candidates, not executed) for every row except row 6:
#   - vendor/etc/thermal-*.conf (35C ramp curve, row 1): still an unreviewed candidate per the document's
#     own text, AND separately mooted by a LATER, already-actioned owner decision (sections 7.A.6-7.A.8
#     of the same document): the owner decided to delete the mi_thermald daemon ENTIRELY, not edit its
#     scene configs -- already implemented in this script's own step 4b/4c (vendor/bin/mi_thermald row in
#     analysis/repack_remove_manifest.tsv, + the init.mi_thermald.rc stanza comment-out), since
#     2026-12-25, well before this session. Editing thermal-*.conf now would be pointless (the daemon
#     that reads them no longer exists) as well as unapproved -- skipped on both grounds.
#   - PowerKeeper 70% soc-limit smali patch (row 2), framepredict_dynconfig.xml trig table (row 3),
#     thermallevel_to_fps.xml refresh-rate map (row 4): all still explicitly candidates awaiting owner
#     review in the document's own words, not wired in here.
# If the owner later approves any of the above, they need their OWN follow-up entry in this script and
# in analysis/DECISIONS.md -- not silently bundled into this step.
#
# ORDERING BUG FIXED 2027-01-01: this edit used to run as "step 8", textually AFTER step 5's
# mkfs.erofs rebuild of the product EROFS tree -- which means it edited the loose extracted directory
# AFTER product_a.img had already been built from the pre-edit tree, so the edit never actually reached
# the final image despite the script logging success. Moved here (before step 5) so mkfs.erofs picks
# up the edited build.prop. See analysis/DECISIONS.md 2027-01-01 "lpmake/avbtool wired in for real"
# entry for the full writeup of this bug and why it had no visible effect until lpmake was real (no
# super.img was ever actually produced before, so nothing downstream could have shown the discrepancy).
BP="extract/product/etc/build.prop"
if [ -f "$BP" ]; then
  python3 - "$BP" <<'PYEOF'
import re, sys
path = sys.argv[1]
text = open(path, encoding="utf-8").read()
pairs = [
    (r"^persist\.sys\.computility\.cpulevel=1$", "persist.sys.computility.cpulevel=5"),
    (r"^persist\.sys\.computility\.gpulevel=1$", "persist.sys.computility.gpulevel=5"),
]
for pattern, replacement in pairs:
    regex = re.compile(pattern, re.MULTILINE)
    text, n = regex.subn(replacement, text)
    if n != 1:
        print(f"EXPECTED exactly 1 match for {pattern!r}, found {n} -- aborting edit", file=sys.stderr)
        sys.exit(1)
open(path, "w", encoding="utf-8").write(text)
print("edited", path, ": computility cpulevel/gpulevel 1 -> 5")
PYEOF
  [ $? -eq 0 ] || { log "build.prop computility edit FAILED"; exit 1; }
  log "edited $BP: persist.sys.computility.cpulevel/gpulevel 1 -> 5"
else
  log "$BP not present in extracted product tree -- expected file missing, stopping"
  exit 1
fi

log "== 5. rebuild the touched EROFS images (mkfs.erofs)"
# TODO: flags below are the documented defaults (lz4 compression, SELinux labels from the pulled
# file_contexts); they are NOT yet verified to reproduce the original "0padding, 4K block" layout
# byte-for-byte. That only affects image-diff size, not correctness, but should be tightened after a
# first real run (compare against bundle/meta/stage_log.txt-era image_facts for each partition).
CTXDIR="$HERE/apks_out/meta/ctx"
declare -A CTXFILE=( [product]="product_file_contexts" [system_ext]="system_ext_file_contexts" [mi_ext]="" [vendor]="vendor_file_contexts" )
for p in $TOUCHED_PARTS; do
  [ -d "extract/$p" ] || continue
  ctx_args=()
  cf="${CTXFILE[$p]:-}"
  if [ -n "$cf" ] && [ -f "$CTXDIR/$cf" ]; then ctx_args=(--file-contexts "$CTXDIR/$cf"); fi
  mkfs.erofs -zlz4 "${ctx_args[@]}" "parts/${p}_a.img.new" "extract/$p" > "$OUT/mkfs_${p}.txt" 2>&1 \
    && log "rebuilt $p: $(stat -c %s "parts/${p}_a.img.new") bytes (was $(stat -c %s "parts/${p}_a.img"))" \
    || { log "mkfs.erofs FAILED for $p"; exit 1; }
  mv "parts/${p}_a.img.new" "parts/${p}_a.img"
done

log "== 6. parse the ORIGINAL lpdump (lpdump_original.txt, step 2) for metadata size/slots, the super device size, and the qti_dynamic_partitions_a/b group max sizes -- no hardcoding, per design doc step 6's own TODO"
LPVARS=$(python3 - "$OUT/lpdump_original.txt" <<'PYEOF'
import re, sys
text = open(sys.argv[1], encoding="utf-8", errors="replace").read()

def grab(pattern, label):
    m = re.search(pattern, text, re.DOTALL)
    if not m:
        print(f"PARSE FAILED for {label} (pattern: {pattern})", file=sys.stderr)
        sys.exit(1)
    return m.group(1)

meta_size  = grab(r"Metadata max size:\s+(\d+) bytes", "metadata max size")
meta_slots = grab(r"Metadata slot count:\s+(\d+)", "metadata slot count")
super_size = grab(r"Partition name: super\b.*?Size:\s+(\d+) bytes", "super device size")
group_a_max = grab(r"Name: qti_dynamic_partitions_a\b.*?Maximum size:\s+(\d+) bytes", "qti_dynamic_partitions_a max size")
group_b_max = grab(r"Name: qti_dynamic_partitions_b\b.*?Maximum size:\s+(\d+) bytes", "qti_dynamic_partitions_b max size")

print(f"META_SIZE={meta_size}")
print(f"META_SLOTS={meta_slots}")
print(f"SUPER_SIZE={super_size}")
print(f"GROUP_A_MAX={group_a_max}")
print(f"GROUP_B_MAX={group_b_max}")
PYEOF
) || { log "lpdump_original.txt parse FAILED -- cannot determine real group/device sizes without guessing, stopping"; exit 1; }
echo "$LPVARS" >> "$OUT/log.txt"
eval "$LPVARS"
log "parsed from lpdump_original.txt: META_SIZE=$META_SIZE META_SLOTS=$META_SLOTS SUPER_SIZE=$SUPER_SIZE GROUP_A_MAX=$GROUP_A_MAX GROUP_B_MAX=$GROUP_B_MAX"

log "== 7. avbtool add_hashtree_footer: link vbmeta/vbmeta_system descriptors to the REAL rebuilt partition content"
# Real, verified-locally-first avbtool invocation (flags confirmed 2027-01-01 by reading
# tools/avb/avbtool.py's own argparse source on DESKTOP-EEP8ODE, then exercised end-to-end against a
# throwaway 5MB test image before being trusted here -- see analysis/DECISIONS.md for the transcript):
#   avbtool add_hashtree_footer --image <img> --partition_name <name> --partition_size 0
#     --hash_algorithm sha256 --do_not_generate_fec --do_not_append_vbmeta_image
#     --output_vbmeta_image <desc.vbmeta>
# --partition_size 0 means (per avbtool's own docstring) "put it right at the end" -- i.e. avbtool grows
# the image in place to exactly data+hashtree size, no partition-size guess needed from us.
# --do_not_generate_fec is a deliberate, explicit simplification, not an oversight: avbtool shells out to
# an external `fec` binary for forward-error-correction codes (confirmed by reading avbtool.py's own
# subprocess.Popen(['fec', ...]) calls), and that binary is not fetched by ci/setup_tools.sh (not an apt
# package on ubuntu-latest either). FEC is a corruption-recovery convenience for an ACTIVELY-VERIFIED
# image; it is not required for the Root Digest itself to be real and correctly computed over the actual
# partition content, and since this device's vbmeta/vbmeta_system are built with --flags 3
# (verification entirely disabled, per section 3 of the design doc and the owner's already-approved
# 2026-12-03 j/k decisions), nothing will ever read the FEC data anyway. Stated plainly: this means the
# rebuilt partitions' hashtree descriptors are real (genuine root digest over genuine rebuilt content)
# but lack the FEC the stock images had.
#
# Partition coverage, stated plainly:
#   - product, system_ext, mi_ext, vendor: all 4 get a REAL hashtree footer appended in place to their
#     freshly mkfs.erofs-rebuilt image (clean slate, no pre-existing tree to account for), and a REAL
#     descriptor file pointing at that real root digest.
#   - system (ext4) is handled EARLIER, in steps 2b/4g/4h/4i above (not here, since mkfs.erofs does not
#     apply to it) -- it now ALSO gets a REAL hashtree footer: the confirmed real ext4-data boundary
#     (1377337344 bytes, re-verified fresh against THIS run's own stock pull in step 2b, then
#     re-verified unchanged by the htmlviewer/AdServices edits in step 4g) is used to truncate away the
#     stale stock hashtree+FEC+footer tail BEFORE avbtool computes a brand-new tree, so the new
#     descriptor's root digest is genuinely computed over real, current ext4 data only -- not over any
#     leftover stale tree/FEC bytes, and not missing any real data either. $AVB_DESC/system.vbmeta
#     (created in step 4h) is included below exactly like the other 4 partitions' descriptors.
# AVB_DESC was already created in step 4h (system.vbmeta written there); mkdir -p is idempotent so this
# is safe to repeat.
AVB_DESC="$W/avb_desc"; mkdir -p "$AVB_DESC"
HASHTREE_PARTS="product system_ext mi_ext vendor"
for p in $HASHTREE_PARTS; do
  img="parts/${p}_a.img"
  [ -s "$img" ] || { log "MISSING $img before avbtool add_hashtree_footer, stopping"; exit 1; }
  size_before=$(stat -c %s "$img")
  python3 "$BIN/avbtool.py" add_hashtree_footer \
    --image "$img" \
    --partition_name "$p" \
    --partition_size 0 \
    --hash_algorithm sha256 \
    --do_not_generate_fec \
    --do_not_append_vbmeta_image \
    --output_vbmeta_image "$AVB_DESC/${p}.vbmeta" \
    > "$OUT/avb_hashtree_${p}.txt" 2>&1
  rc=$?
  size_after=$(stat -c %s "$img" 2>/dev/null || echo "?")
  if [ "$rc" -ne 0 ]; then
    log "avbtool add_hashtree_footer FAILED for $p (exit=$rc) -- see $OUT/avb_hashtree_${p}.txt, stopping before lpmake"
    exit 1
  fi
  log "add_hashtree_footer OK for $p: $img grew $size_before -> $size_after bytes, descriptor $AVB_DESC/${p}.vbmeta"
done

log "== 8. lpmake: re-pack super.raw with the rebuilt (+hashtree-footer-grown) images, everything else unchanged"
# Real sizes only -- every one of the 8 *_a image sizes below is read back with 'stat -c %s' from the
# actual files on disk AFTER steps 5 and 7 ran (i.e. post mkfs.erofs rebuild AND post avbtool hashtree
# growth for the 4 touched EROFS partitions), never assumed or copied from an earlier run's numbers.
declare -A PART_SIZE
total=0
for p in $ALL_PARTS_A; do
  img="parts/${p}_a.img"
  [ -s "$img" ] || { log "MISSING $img before lpmake, stopping"; exit 1; }
  sz=$(stat -c %s "$img")
  PART_SIZE[$p]=$sz
  total=$((total+sz))
  log "  ${p}_a: $sz bytes"
done
log "sum of all 8 *_a images: $total bytes -- qti_dynamic_partitions_a budget (from lpdump_original.txt): $GROUP_A_MAX bytes"
if [ "$total" -gt "$GROUP_A_MAX" ]; then
  log "LPMAKE BUDGET EXCEEDED: rebuilt partitions total $total bytes > qti_dynamic_partitions_a budget $GROUP_A_MAX bytes."
  log "STOPPING HERE, per instructions -- not forcing a super.raw that would not actually fit on the device."
  exit 1
fi
log "budget OK: $total <= $GROUP_A_MAX (slack $((GROUP_A_MAX - total)) bytes)"

LPMAKE_ARGS=(--metadata-size "$META_SIZE" --metadata-slots "$META_SLOTS" \
  --device "super:$SUPER_SIZE" \
  --group "qti_dynamic_partitions_a:$GROUP_A_MAX" \
  --group "qti_dynamic_partitions_b:$GROUP_B_MAX" \
  --virtual-ab)
# --virtual-ab is required here, not optional: bundle/meta/lpdump.txt's own "Header flags:
# virtual_ab_device" line (confirmed again in this run's own lpdump_original.txt) shows the stock
# super.img's metadata header carries this flag -- omitting it from lpmake would produce a
# structurally different (non virtual-A/B) metadata header even though the partition/group layout
# looks the same, confirmed by reading the real lpmake.cc source (android.googlesource.com
# platform/system/extras, partition_tools/lpmake.cc) rather than assumed from memory.
for p in $ALL_PARTS_A; do
  LPMAKE_ARGS+=(--partition "${p}_a:readonly:${PART_SIZE[$p]}:qti_dynamic_partitions_a" --image "${p}_a=parts/${p}_a.img")
  LPMAKE_ARGS+=(--partition "${p}_b:readonly:0:qti_dynamic_partitions_b")
done
lpmake "${LPMAKE_ARGS[@]}" --output super_new.raw > "$OUT/lpmake.txt" 2>&1
lpmake_rc=$?
if [ "$lpmake_rc" -ne 0 ] || [ ! -s super_new.raw ]; then
  log "lpmake FAILED (exit=$lpmake_rc) -- see $OUT/lpmake.txt, stopping"
  exit 1
fi
log "lpmake OK: super_new.raw = $(stat -c %s super_new.raw) bytes"
lpdumps super_new.raw > "$OUT/lpdump_rebuilt.txt" 2>&1
log "wrote $OUT/lpdump_rebuilt.txt -- compare against lpdump_original.txt to sanity-check metadata version/group/partition layout before trusting this image"

log "== 9. img2simg: raw -> sparse (fastboot-ready, matches bundle/pkg/flash_all.sh's expectation)"
img2simg super_new.raw "$OUT/super.img" > "$OUT/img2simg.txt" 2>&1
if [ $? -ne 0 ] || [ ! -s "$OUT/super.img" ]; then
  log "img2simg FAILED -- see $OUT/img2simg.txt, stopping"
  exit 1
fi
log "img2simg OK: $OUT/super.img = $(stat -c %s "$OUT/super.img") bytes (sparse)"

log "== 10. avbtool make_vbmeta_image: vbmeta_system.img (product+system+system_ext) and vbmeta.img (mi_ext+vendor), flags=3 unsigned"
# Exact recipe already verified manually on DESKTOP-EEP8ODE earlier 2027-01-01 (avbtool make_vbmeta_image
# --flags 3 --padding_size 4096, no --algorithm/--key => default Algorithm NONE) -- unchanged here except
# for the added --include_descriptors_from_image pointing at step 7's real per-partition descriptor
# files (step 4h's for system), so this vbmeta/vbmeta_system pair is genuinely linked to the rebuilt
# partitions' content, not the bare zero-descriptor image the manual verification alone produced, and
# now matches stock's own vbmeta_system descriptor SET (product+system+system_ext, bundle/avb/
# vbmeta_system.txt) -- not just a subset of it. No --chain_partition descriptor
# for recovery/vbmeta_system is added: the stock top-level vbmeta's chain descriptors only have meaning
# if the chained partition is itself signed with a corresponding key, which vbmeta_system here is not
# (Algorithm NONE, matching the verification-disabled design) -- adding an unusable chain descriptor
# would imply a verification relationship that does not actually exist, which is exactly the kind of
# false linkage this task asked not to fake. --flags 3 at the top already disables the entire chain
# unconditionally (section 3 of the design doc), so omitting the chain descriptor changes nothing
# functionally.
python3 "$BIN/avbtool.py" make_vbmeta_image \
  --flags 3 --padding_size 4096 \
  --include_descriptors_from_image "$AVB_DESC/product.vbmeta" \
  --include_descriptors_from_image "$AVB_DESC/system.vbmeta" \
  --include_descriptors_from_image "$AVB_DESC/system_ext.vbmeta" \
  --output "$OUT/vbmeta_system.img" > "$OUT/avb_make_vbmeta_system.txt" 2>&1
if [ $? -ne 0 ] || [ ! -s "$OUT/vbmeta_system.img" ]; then
  log "avbtool make_vbmeta_image FAILED for vbmeta_system.img -- see $OUT/avb_make_vbmeta_system.txt, stopping"
  exit 1
fi
python3 "$BIN/avbtool.py" make_vbmeta_image \
  --flags 3 --padding_size 4096 \
  --include_descriptors_from_image "$AVB_DESC/mi_ext.vbmeta" \
  --include_descriptors_from_image "$AVB_DESC/vendor.vbmeta" \
  --output "$OUT/vbmeta.img" > "$OUT/avb_make_vbmeta.txt" 2>&1
if [ $? -ne 0 ] || [ ! -s "$OUT/vbmeta.img" ]; then
  log "avbtool make_vbmeta_image FAILED for vbmeta.img -- see $OUT/avb_make_vbmeta.txt, stopping"
  exit 1
fi
log "vbmeta_system.img = $(stat -c %s "$OUT/vbmeta_system.img") bytes (hashtree: product, system, system_ext)"
log "vbmeta.img         = $(stat -c %s "$OUT/vbmeta.img") bytes (hashtree: mi_ext, vendor)"
python3 "$BIN/avbtool.py" info_image --image "$OUT/vbmeta.img"        > "$OUT/avb_info_vbmeta.txt" 2>&1
python3 "$BIN/avbtool.py" info_image --image "$OUT/vbmeta_system.img" > "$OUT/avb_info_vbmeta_system.txt" 2>&1

cat > "$OUT/FLASHING_README.txt" <<README
This repack_out.tar.gz was produced by ci/repack_job.sh (mode=repack). Read this before flashing.

AVB / verification:
  vbmeta.img and vbmeta_system.img are built with --flags 3 (hashtree-disabled | verification-disabled)
  and Algorithm NONE (unsigned). This is the owner-approved, already-verified recipe for this project
  (analysis/DECISIONS.md 2026-12-03 j/k, re-confirmed 2027-01-01): it is safe ONLY because this device's
  bootloader is already unlocked. Do not flash this vbmeta pair on a locked bootloader.

  Partition linkage, stated precisely:
    - product, system_ext, mi_ext, vendor, system: each has a REAL avbtool add_hashtree_footer hashtree
      descriptor computed over this run's actual rebuilt/edited partition image (no FEC -- see
      analysis/DECISIONS.md for why FEC was omitted; harmless since verification is fully disabled).
      system (ext4) is the newest addition (2027-01-01 follow-up): its stock hashtree+FEC tail is
      dropped (truncated) and a brand-new tree is computed over the real, current (post-htmlviewer/
      AdServices-edit) ext4 data only, using the real ext4-data boundary re-confirmed fresh against
      THIS run's own stock pull (steps 2b/4g/4h/4i) -- genuinely linked, not faked.
    - boot/dtbo/vendor_boot/recovery: untouched by this job, not repacked, their stock hash descriptors
      are not reproduced here (they are not part of super.img and this job never touches those files).

  odm/system_dlkm/vendor_dlkm inside super.img are carried through byte-identical from the stock pull.

This is a DAILY/debug repack build, not a Xiaomi-signed release. Flash entirely at your own risk.
README
log "wrote $OUT/FLASHING_README.txt"

cd "$HERE"
tar -czf repack_out.tar.gz repack_out
log "DONE"
