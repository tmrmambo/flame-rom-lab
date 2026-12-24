#!/usr/bin/env bash
# repack_job.sh <firmware_url>
#
# SCAFFOLD -- design + partial implementation, NOT exercised in CI yet. See
# analysis/reports/firmware_repack/ci_repack_pipeline_design.md for the full writeup, open items and why
# this is scoped the way it is (EROFS-only: product/system_ext/mi_ext; system_a/ext4 and every unmodified
# dynamic partition are left byte-identical).
#
# Needs analysis/repack_manifest.tsv to have real source_url values (currently all TODO) before step 3
# can do anything -- see design doc section "Open items", item 1. Until then this job will download the
# firmware, unpack super.img, extract the 3 EROFS trees, report what IS and ISN'T injectable, and stop
# before rebuilding -- it will not silently produce a broken image.
set -uo pipefail
URL="${1:?firmware url required}"
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
W="$HOME/work"; mkdir -p "$W"; cd "$W"
OUT="$HERE/repack_out"; mkdir -p "$OUT"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$OUT/log.txt"; }

TOUCHED_PARTS="product system_ext mi_ext"   # EROFS-only milestone; system/vendor/odm/etc. untouched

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

log "== 3. extract the 3 touched EROFS partitions to trees (no mount needed)"
mkdir -p extract
for p in $TOUCHED_PARTS; do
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

log "== 5. rebuild the touched EROFS images (mkfs.erofs)"
# TODO: flags below are the documented defaults (lz4 compression, SELinux labels from the pulled
# file_contexts); they are NOT yet verified to reproduce the original "0padding, 4K block" layout
# byte-for-byte. That only affects image-diff size, not correctness, but should be tightened after a
# first real run (compare against bundle/meta/stage_log.txt-era image_facts for each partition).
CTXDIR="$HERE/apks_out/meta/ctx"
declare -A CTXFILE=( [product]="product_file_contexts" [system_ext]="system_ext_file_contexts" [mi_ext]="" )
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

log "== 6. lpmake: re-pack super.raw with the 3 rebuilt images, everything else unchanged"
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

log "== 8. TODO placeholder: product/etc/build.prop line + vendor/etc/thermal-*.conf edits"
log "PERF_BASELINE_DRAFT.md is still investigation/draft (no changes executed per its own status line);"
log "this step intentionally does nothing. Wire in the real edit list once that doc reaches a decision."

cd "$HERE"
tar -czf repack_out.tar.gz repack_out
log "DONE (partial -- see TODOs above before this can produce a flashable image)"
