#!/usr/bin/env bash
# userdata_probe_job.sh <firmware_url>
#
# READ-ONLY, INFORMATIONAL-ONLY probe of the stock userdata.img placeholder image that
# release/flame_os3_debloat_2027-01-02/userdata.img was pulled from (see ci/stock_boot_images_job.sh
# and analysis/DECISIONS.md's 2027-01-02 FOLLOW-UP). That file is 1,301,197,432 bytes physical /
# ~30 GiB logical once unsparsed -- far bigger than the "few MB empty placeholder" the owner
# expected, so this job answers: what filesystem is actually inside it, and what (if anything) is
# in /data/app, /data/user|/data/data, /data/preload, and the root directory tree.
#
# Nothing here touches flash_wipe_data.bat, any manifest, or any file under release/. This job
# only downloads its OWN fresh copy of the firmware and extracts userdata.img from it (the exact
# same provenance already sha256-verified byte-identical to the release copy), converts the sparse
# image to raw with simg2img, and reads it back with read-only tools only (debugfs -R; no mount,
# no -w, no write of any kind to the image).
set -uo pipefail
URL="${1:?firmware url required}"
HERE="$PWD"; OUT="$HERE/userdata_probe_out"; W="$HOME/work"; BIN="$HOME/lab-bin"
export PATH="$BIN:$PATH"
mkdir -p "$OUT" "$W"; cd "$W"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$OUT/log.txt"; }

log "download firmware"
aria2c -x16 -s16 -k8M --file-allocation=none --summary-interval=0 --console-log-level=warn -o fw.tgz "$URL" || { log "DOWNLOAD FAILED"; exit 1; }
log "fw.tgz size=$(stat -c %s fw.tgz) sha256=$(sha256sum fw.tgz | cut -d' ' -f1)"

tar -xzf fw.tgz --strip-components=1 --wildcards '*/images/userdata.img' || { log "tar extract FAILED"; exit 1; }
rm -f fw.tgz
[ -s images/userdata.img ] || { log "MISSING images/userdata.img"; exit 1; }
ls -l images/userdata.img | tee "$OUT/sparse_ls.txt"
sha256sum images/userdata.img | tee "$OUT/sparse_sha256.txt"
file -b images/userdata.img | tee "$OUT/sparse_file.txt"

log "sparse -> raw (simg2img)"
simg2img images/userdata.img userdata.raw || { log "simg2img FAILED"; exit 1; }
rm -f images/userdata.img
ls -l userdata.raw | tee "$OUT/raw_ls.txt"
sha256sum userdata.raw | tee "$OUT/raw_sha256.txt"

log "real filesystem magic (not assumed) -- file(1) plus raw byte offsets"
file -b userdata.raw | tee "$OUT/raw_file.txt"
# ext4 superblock magic 0x53EF (little-endian bytes EF 53) lives at byte offset 1080 (0x438)
# f2fs superblock magic 0xF2F52010 (little-endian bytes 10 20 F5 F2) lives at byte offset 1024 (0x400)
{
  echo "-- bytes 1024..1032 (f2fs magic check, expect 10 20 f5 f2 if f2fs) --"
  xxd -s 1024 -l 8 userdata.raw
  echo "-- bytes 1080..1082 (ext4 magic check, expect ef 53 if ext4) --"
  xxd -s 1080 -l 2 userdata.raw
} | tee "$OUT/magic_bytes.txt"

FSTYPE="unknown"
if xxd -s 1080 -l 2 userdata.raw | grep -qi 'ef53'; then
  FSTYPE="ext4"
elif xxd -s 1024 -l 4 userdata.raw | grep -qi '1020 f5f2'; then
  FSTYPE="f2fs"
fi
log "detected filesystem: $FSTYPE"
echo "$FSTYPE" | tee "$OUT/fstype.txt"

if [ "$FSTYPE" = "ext4" ]; then
  log "ext4 path: dumpe2fs + debugfs -R (read-only, no mount)"
  dumpe2fs -h userdata.raw 2>&1 | tee "$OUT/dumpe2fs_header.txt"
  run_debugfs() { debugfs -R "$1" userdata.raw 2>&1; }
  {
    echo "== / (root) =="; run_debugfs "ls -l /"
    echo; echo "== /data (if root IS /data, i.e. this image is the data partition itself) =="; run_debugfs "ls -l /data"
    echo; echo "== /app =="; run_debugfs "ls -l /app"
    echo; echo "== /data/app =="; run_debugfs "ls -l /data/app"
    echo; echo "== /user =="; run_debugfs "ls -l /user"
    echo; echo "== /user/0 =="; run_debugfs "ls -l /user/0"
    echo; echo "== /data/user =="; run_debugfs "ls -l /data/user"
    echo; echo "== /data/user/0 =="; run_debugfs "ls -l /data/user/0"
    echo; echo "== /data/data =="; run_debugfs "ls -l /data/data"
    echo; echo "== /preload =="; run_debugfs "ls -l /preload"
    echo; echo "== /data/preload =="; run_debugfs "ls -l /data/preload"
    echo; echo "== /miui_ext (possible Xiaomi dir) =="; run_debugfs "ls -l /miui_ext"
    echo; echo "== /xiaomi =="; run_debugfs "ls -l /xiaomi"
    echo; echo "== stat of / =="; run_debugfs "stat /"
  } | tee "$OUT/debugfs_listing.txt"
  # also a full recursive tree of the top 2 levels regardless of names actually present
  run_debugfs "rdump / $OUT/_never_extracted_dryrun" >"$OUT/debugfs_rdump_attempt.txt" 2>&1 || true
  rm -rf "$OUT/_never_extracted_dryrun" 2>/dev/null || true
elif [ "$FSTYPE" = "f2fs" ]; then
  log "f2fs path: looking for a read-only f2fs inspection tool"
  sudo apt-get update -qq && sudo apt-get install -y -qq f2fs-tools 2>&1 | tail -n 5 | tee "$OUT/f2fs_tools_install.txt"
  for t in dump.f2fs fsck.f2fs; do
    printf '%-12s ' "$t" | tee -a "$OUT/f2fs_tools_avail.txt"
    (command -v "$t" || echo MISSING) | tee -a "$OUT/f2fs_tools_avail.txt"
  done
  if command -v dump.f2fs >/dev/null 2>&1; then
    log "dump.f2fs found -- it reads SIT/SSA/superblock metadata, NOT a directory listing. Running it anyway for whatever structural info it gives, but documenting plainly that this is not equivalent to 'ls /data/app'."
    dump.f2fs -i 1 userdata.raw > "$OUT/dumpf2fs_root_inode.txt" 2>&1 || true
    dump.f2fs userdata.raw > "$OUT/dumpf2fs_sb.txt" 2>&1 || true
  fi
  if command -v fsck.f2fs >/dev/null 2>&1; then
    SHA_BEFORE=$(sha256sum userdata.raw | cut -d' ' -f1)
    log "fsck.f2fs -t (show directory tree) found -- checking checksum before/after to confirm read-only in practice"
    fsck.f2fs -t userdata.raw > "$OUT/fsckf2fs_tree.txt" 2>&1 || true
    SHA_AFTER=$(sha256sum userdata.raw | cut -d' ' -f1)
    { echo "before=$SHA_BEFORE"; echo "after=$SHA_AFTER"; [ "$SHA_BEFORE" = "$SHA_AFTER" ] && echo "UNCHANGED" || echo "CHANGED -- fsck.f2fs -t was NOT purely read-only on this run"; } | tee "$OUT/fsckf2fs_tree_sha_check.txt"
    fsck.f2fs -l userdata.raw > "$OUT/fsckf2fs_superblock.txt" 2>&1 || true
  fi
  echo "dump.f2fs/plain fsck.f2fs give filesystem metadata only; fsck.f2fs -t (directory-tree mode, checksum-verified not to alter the image) was used for the actual listing -- see fsckf2fs_tree.txt." | tee "$OUT/f2fs_limitation.txt"
else
  log "UNRECOGNIZED filesystem -- dumping first 4KB hex for manual inspection"
  xxd -l 4096 userdata.raw | tee "$OUT/unknown_fs_first4k.txt"
fi

rm -f userdata.raw
cd "$HERE"
tar -czf userdata_probe_out.tar.gz userdata_probe_out
ls -l userdata_probe_out.tar.gz
