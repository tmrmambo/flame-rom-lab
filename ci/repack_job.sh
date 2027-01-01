#!/usr/bin/env bash
# repack_job.sh <firmware_url>
#
# SCAFFOLD -- design + partial implementation, NOT exercised in CI yet. See
# analysis/reports/firmware_repack/ci_repack_pipeline_design.md for the full writeup, open items and why
# this is scoped the way it is (EROFS-only: product/system_ext/mi_ext, plus vendor added 2026-12-25 for
# exactly one removal (mi_thermald); system_a/ext4 and every other unmodified dynamic partition are left
# byte-identical).
#
# Needs analysis/repack_manifest.tsv to have real source_url values (currently all TODO) before step 3
# can do anything -- see design doc section "Open items", item 1. Until then this job will download the
# firmware, unpack super.img, extract the 4 EROFS trees, report what IS and ISN'T injectable, and stop
# before rebuilding -- it will not silently produce a broken image.
set -uo pipefail
URL="${1:?firmware url required}"
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
W="$HOME/work"; mkdir -p "$W"; cd "$W"
OUT="$HERE/repack_out"; mkdir -p "$OUT"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$OUT/log.txt"; }

TOUCHED_PARTS="product system_ext mi_ext vendor system"   # EROFS milestone (product/system_ext/mi_ext) + vendor (one removal) + system (ext4, added 2027-01-01, see below).
# vendor added 2026-12-25 for exactly one removal: the mi_thermald native daemon binary + its init.rc
# service stanza (analysis/reports/perf_cleanup/mi_thermald_full_function_inventory.md,
# PERF_BASELINE_DRAFT.md section 7.A.6). Confirmed EROFS from real extracted evidence, not assumed from
# the design doc summary (analysis/DECISIONS.md: "product / system_ext / mi_ext / vendor / odm are EROFS
# (lz4 0padding, 4K blocks)", sourced from the apks job's `file -b` image_facts dump).
#
# system added 2027-01-01 for: (a) the com.android.htmlviewer dex patch write-back (step 4d below) and
# (b) the DELETE-GUARDED com.google.android.adservices APEX removal (step 4e below, 23 files,
# analysis/repack_remove_manifest.tsv rows 30-52). system_a.img is ext4 + shared_blocks, NOT EROFS --
# it is deliberately EXCLUDED from the generic "extract with fsck.erofs / rebuild with mkfs.erofs"
# loops below (steps 3 and 5 both skip it explicitly) and handled by its own two dedicated steps that
# edit the raw image directly (debugfs / ci/imgtest.py), per analysis/reports/firmware_repack/
# system_partition_delete_design.md. A real `mount -o loop,rw` alternative was tried and tested first
# (2027-01-01, ci/mount_rw_test.sh, CI runs 53114736906 and 53115730391) and FAILED outright on both
# attempts (`mount -o loop,rw` AND a manual losetup+mount retry, both exit 32 "wrong fs type, bad
# option, bad superblock") -- consistent with upstream reports that EXT4_FEATURE_RO_COMPAT_SHARED_BLOCKS
# has never had kernel write support (it is a build-time-only, permanently-read-only-by-design ext4
# feature), not a permissions or CI-environment quirk. See analysis/DECISIONS.md 2027-01-01 entry for
# the full evidence. debugfs stays the method.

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
    log "deferring system-partition remove row ($part$path) to step 4e (ext4 debugfs delete, not an extracted-tree rm -f)"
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

log "== 4d. system (ext4): com.android.htmlviewer dex-patch write-back (ci/imgtest.py, proven 2026-12-03 k / run 47114682541)"
# Not the generic repack_manifest.tsv tree-copy loop (step 4 above): system_a.img is a raw ext4 image,
# never extracted to a tree (step 3 skips it). This reuses the exact block-overwrite method already
# proven for this same file: overwrite the inode's data blocks at their physical positions, shrink
# i_size with a raw 4-byte inode write, relocate any self-dedup (same-inode) duplicate block into a
# spare tail block -- all read-only-checked first, abort if anything does not match the preconditions
# ci/imgtest.py already enforces (no block of the file shared with ANOTHER inode, extent tree depth 0,
# new file must not be larger than the original). Real asset source: GitHub Release "pilot-htmlviewer-1"
# (analysis/DECISIONS.md 2026-12-03 i/k; analysis/BUILD_MANIFEST.md line 27's pointer), same URL this
# project's own mode=imgtest CI job already fetches (.github/workflows/lab.yml).
HTMLVIEWER_URL="https://github.com/tmrmambo/flame-rom-lab/releases/download/pilot-htmlviewer-1/HTMLViewer_patched.apk"
HTMLVIEWER_PATH_IN_IMG="/system/priv-app/HTMLViewer/HTMLViewer.apk"
HV_OUT="$OUT/htmlviewer_imgtest"; mkdir -p "$HV_OUT"
curl -fsSL --retry 3 -o "$W/htmlviewer_patched.apk" "$HTMLVIEWER_URL" || { log "HTMLViewer patched-APK download FAILED"; exit 1; }
sha256sum "$W/htmlviewer_patched.apk" | tee "$HV_OUT/patched.sha256"
cp "parts/system_a.img" "$W/system_a_pre_htmlviewer.img"   # read-only reference for imgtest.py's "orig" argument
python3 "$HERE/ci/imgtest.py" "$W/system_a_pre_htmlviewer.img" "parts/system_a.img" "$W/htmlviewer_patched.apk" \
  "$HTMLVIEWER_PATH_IN_IMG" "$HV_OUT" --apply 2>&1 | tee "$HV_OUT/log.txt"
HV_VERDICT=$(python3 -c "import json;print(json.load(open('$HV_OUT/report.json'))['verdict'])" 2>/dev/null || echo "NO_REPORT")
log "htmlviewer write-back verdict=$HV_VERDICT"
case "$HV_VERDICT" in
  applied_ok) log "htmlviewer write-back OK, parts/system_a.img updated in place" ;;
  *) log "htmlviewer write-back FAILED or inconclusive (verdict=$HV_VERDICT) -- see $HV_OUT/report.json and log.txt, stopping"; exit 1 ;;
esac

log "== 4e. system (ext4): com.google.android.adservices DELETE-GUARDED removal (debugfs, 4-phase design)"
# analysis/reports/firmware_repack/system_partition_delete_design.md, full rationale + risk assessment.
# 4 phases, each a hard gate -- a failure at any phase stops before lpmake/vbmeta ever run:
#   1 (system_delete_check.py): read-only precheck -- stat/extent-map every of the 23 targets, resolve
#     the real path-prefix convention against the live image (not assumed), sweep EVERY inode in the
#     filesystem for any physical block also mapped by a SURVIVING inode (shared_blocks has no on-disk
#     reference count, so there is no shortcut).
#   2 (system_delete_apply.sh): the real `debugfs -w rm` deletion, generated from phase 1's own
#     already-resolved target list.
#   3 (system_delete_restore_shared.py): re-mark allocated any block phase 1 found still needed by a
#     surviving inode (expected to be a no-op for these 23 files, but checked, not assumed).
#   4 (check_e2fsck_diff.py): e2fsck -fn before vs. after, strict allowlist (only the two benign
#     free-blocks/free-inodes summary-counter lines may differ) -- CI-blocking, not advisory.
SYS_OUT="$OUT/system_delete"; mkdir -p "$SYS_OUT"
cp "parts/system_a.img" "$W/system_a_before_delete.img"   # Phase 0 / Phase 4 "before" reference
python3 "$HERE/ci/system_delete_check.py" "parts/system_a.img" "$REMOVE_MANIFEST" "$SYS_OUT" \
  || { log "system delete Phase 1 (precheck) BLOCKED -- see $SYS_OUT/precheck_report.json, stopping"; exit 1; }
bash "$HERE/ci/system_delete_apply.sh" "parts/system_a.img" "$SYS_OUT/precheck_report.json" "$SYS_OUT" \
  || { log "system delete Phase 2 (debugfs rm) FAILED -- see $SYS_OUT/rm_log.txt, stopping"; exit 1; }
python3 "$HERE/ci/system_delete_restore_shared.py" "parts/system_a.img" "$SYS_OUT/precheck_report.json" \
  || { log "system delete Phase 3 (shared-block restore) FAILED, stopping"; exit 1; }
e2fsck -fn "$W/system_a_before_delete.img" > "$SYS_OUT/e2fsck_before.txt" 2>&1; e2fsck_before_rc=$?
e2fsck -fn "parts/system_a.img"            > "$SYS_OUT/e2fsck_after.txt"  2>&1; e2fsck_after_rc=$?
log "e2fsck -fn exit codes: before=$e2fsck_before_rc after=$e2fsck_after_rc (0=clean; e2fsck's own convention, -n means report-only so 1 here means it found something it WOULD fix, i.e. not actually clean)"
if [ "$e2fsck_after_rc" -gt "$e2fsck_before_rc" ]; then
  log "system delete Phase 4 FAILED -- e2fsck -fn exit code got WORSE after the edit ($e2fsck_before_rc -> $e2fsck_after_rc), stopping before lpmake"
  exit 1
fi
python3 "$HERE/ci/check_e2fsck_diff.py" "$SYS_OUT/e2fsck_before.txt" "$SYS_OUT/e2fsck_after.txt" \
  || { log "system delete Phase 4 (e2fsck -fn strict gate) FAILED -- unexplained filesystem diff, stopping before lpmake"; exit 1; }
log "system (ext4) AdServices deletion: all 4 phases OK, parts/system_a.img updated in place"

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

log "== 6. lpmake: re-pack super.raw with the rebuilt images, everything else unchanged"
# TODO: this is a template, not a verified command. Group/partition layout (names, qti_dynamic_partitions_a
# max size 7715422208 bytes, metadata-size 65536, metadata-slots 3) is read back from lpdump_original.txt
# (see bundle/meta/lpdump.txt in the already-pulled bundle for the authoritative values at analysis time).
# A real run must (a) recompute total bytes of all 8 *_a images against the group max and FAIL LOUD if over
# budget, not silently truncate, and (b) decide whether *_b slots stay empty (as pulled) or need placeholder
# zero-length declarations for lpmake to accept the layout.
log "lpmake step intentionally left as a template -- see design doc section 4 step 6. Not run."
log "Would be roughly: lpmake --metadata-size 65536 --metadata-slots 3 --device super:<super_size> \\"
log "  --group qti_dynamic_partitions_a:7715422208 --group qti_dynamic_partitions_b:7715422208 \\"
log "  --partition odm_a:readonly:<sz>:qti_dynamic_partitions_a --image odm_a=parts/odm_a.img \\"
log "  ... (one pair per partition, sizes from 'stat -c %s') --sparse --output super_new.img"

log "== 7+. vbmeta (flags=3, unsigned) -- also a template pending a real rebuilt super.img to pair it with"
log "python3 \$BIN/avbtool.py make_vbmeta_image --flags 3 --padding_size 4096 --output vbmeta_new.img"
log "python3 \$BIN/avbtool.py make_vbmeta_image --flags 3 --padding_size 4096 --output vbmeta_system_new.img"

log "== 8. product/etc/build.prop: persist.sys.computility.cpulevel/gpulevel 1 -> 5 (OWNER-APPROVED 2026-12-24)"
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

cd "$HERE"
tar -czf repack_out.tar.gz repack_out
log "DONE (partial -- see TODOs above before this can produce a flashable image)"
