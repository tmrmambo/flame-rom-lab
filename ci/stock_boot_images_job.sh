#!/usr/bin/env bash
# Pull the 6 untouched-by-this-project stock partition images (boot, vendor_boot, dtbo,
# recovery, metadata, userdata) straight out of the OS3 target firmware tgz, unmodified,
# for release packaging. No patch/repack logic touches these -- they are carried through
# byte-identical, exactly like ci/boot_only.sh / ci/recovery_job.sh already do when they
# pull the same images for their own (text-only) analysis. This job instead keeps and
# uploads the raw .img files themselves, plus their sha256, so they can be bundled with
# super.img/vbmeta*.img into a single flashable "AP part" release folder. metadata.img and
# userdata.img are the stock placeholder images flash_all.bat flashes back after erasing
# those partitions (expected to be small filesystem-header-only sparse images, not full
# partition-size dumps) -- added here for the flash_wipe_data.bat erase+flash fix.
# usage: stock_boot_images_job.sh <firmware_url>
set -uo pipefail
URL="${1:?firmware url required}"
HERE="$PWD"; OUT="$HERE/stock_boot_images_out"; W="$HOME/work"; BIN="$HOME/lab-bin"
export PATH="$BIN:$PATH"
mkdir -p "$OUT" "$W"; cd "$W"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$OUT/log.txt"; }
aria2c -x16 -s16 -k8M --file-allocation=none --summary-interval=0 --console-log-level=warn -o fw.tgz "$URL" || { log "DOWNLOAD FAILED"; exit 1; }
log "fw.tgz size=$(stat -c %s fw.tgz) sha256=$(sha256sum fw.tgz | cut -d' ' -f1)"
tar -xzf fw.tgz --strip-components=1 --wildcards \
  '*/images/boot.img' '*/images/vendor_boot.img' '*/images/dtbo.img' '*/images/recovery.img' \
  '*/images/metadata.img' '*/images/userdata.img' \
  || { log "tar extract FAILED"; exit 1; }
rm -f fw.tgz
for f in boot vendor_boot dtbo recovery metadata userdata; do
  [ -s "images/$f.img" ] || { log "MISSING images/$f.img"; exit 1; }
  cp "images/$f.img" "$OUT/$f.img"
done
( cd "$OUT" && sha256sum *.img ) | tee "$OUT/sha256.txt"
ls -l "$OUT"/*.img | tee "$OUT/ls.txt"
( cd "$OUT" && file *.img ) | tee "$OUT/file.txt"
cd "$HERE"; tar -cf stock_boot_images_out.tar stock_boot_images_out
ls -l stock_boot_images_out.tar
