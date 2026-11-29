#!/usr/bin/env bash
# Extract the recovery 'version_mismatch' screen image(s) and the recovery binary strings that decide when they are shown.
# usage: recimg_job.sh <firmware_url>      (read-only analysis, nothing is modified)
set -uo pipefail
URL="${1:?firmware url required}"
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
OUT="$HERE/recimg_out"; mkdir -p "$OUT/png"; W="$HOME/work"; mkdir -p "$W"; cd "$W"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$OUT/log.txt"; }
aria2c -x16 -s16 -k8M --file-allocation=none --summary-interval=0 --console-log-level=warn -o fw.tgz "$URL" || exit 1
tar -xzf fw.tgz --strip-components=1 --wildcards '*/images/recovery.img' && rm -f fw.tgz
curl -fsSL --retry 3 "https://android.googlesource.com/platform/system/tools/mkbootimg/+/refs/heads/main/unpack_bootimg.py?format=TEXT" | base64 -d > "$BIN/unpack_bootimg.py"
python3 "$BIN/unpack_bootimg.py" --boot_img images/recovery.img --out bi_recovery > "$OUT/recovery_header.txt" 2>&1
d="$W/rd"; mkdir -p "$d"
for rd in bi_recovery/*ramdisk*; do
  [ -s "$rd" ] || continue
  rdabs=$(realpath "$rd")
  case "$(file -b "$rdabs")" in
    *LZ4*)  lz4 -dc "$rdabs" | ( cd "$d" && cpio -idm --no-absolute-filenames 2>/dev/null ) ;;
    *gzip*) gzip -dc "$rdabs" | ( cd "$d" && cpio -idm --no-absolute-filenames 2>/dev/null ) ;;
    *cpio*) ( cd "$d" && cpio -idm --no-absolute-filenames < "$rdabs" 2>/dev/null ) ;;
  esac
done
log "ramdisk files: $(find "$d" -type f | wc -l)"
( cd "$d" && find . -type f | sort ) > "$OUT/all_files.txt"
# 1) every image/text resource whose name mentions mismatch / unsupported / version / device / region / lock
find "$d" -type f \( -iname '*mismatch*' -o -iname '*unsupport*' -o -iname '*region*' -o -iname '*lock*' \) | while read -r f; do
  rel="${f#$d/}"; mkdir -p "$OUT/png/$(dirname "$rel")"; cp "$f" "$OUT/png/$rel"
done
find "$OUT/png" -type f | sort > "$OUT/png_list.txt"
# 2) English image directory listing (to see which screens exist)
find "$d" -type d -path '*images/en' | head -n 1 | while read -r e; do ls -l "$e" > "$OUT/en_images_ls.txt"; done
# 3) the recovery binary: handlers and the properties/files it reads
for f in $(find "$d" -type f -name recovery | head -n 2); do
  n=$(echo "$f" | tr '/' '_')
  { strings -a -n 4 "$f"; strings -a -el -n 4 "$f"; } 2>/dev/null | sort -u > "$OUT/strings_$n.txt"
  grep -nE 'show_|_mismatch|lock_region|customized|hwc|ro\.boot|ro\.miui|ro\.product|region|bootloader_message|--[a-z_]+=?' "$OUT/strings_$n.txt" | head -n 400 > "$OUT/key_$n.txt"
done
# 4) the recovery config files that may name a locale or screen
find "$d" -maxdepth 3 -type f \( -name '*.prop' -o -name 'init*.rc' -o -name '*.xml' \) | head -n 60 | while read -r f; do echo "== ${f#$d/}"; head -n 40 "$f"; done > "$OUT/recovery_cfg.txt" 2>/dev/null
cd "$HERE" && tar -czf recimg_out.tar.gz recimg_out
ls -l recimg_out.tar.gz
