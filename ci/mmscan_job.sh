#!/usr/bin/env bash
# Scan every mounted partition (dex of all APK/JAR, .so, native binaries, text) for the identifiers behind 'Unsupported software'.
# Read-only.  usage: mmscan_job.sh <firmware_url>
set -uo pipefail
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
bash "$HERE/ci/prep_mount.sh" "$1" || exit 1
OUT="$HERE/mmscan_out"; mkdir -p "$OUT"
echo "[$(date +%H:%M:%S)] scan start"
sudo python3 "$HERE/ci/mmscan.py" /mnt/lab "$OUT" 2>&1 | tee "$OUT/log.txt"
echo "[$(date +%H:%M:%S)] scan done"
wc -l "$OUT/hits.tsv"
cd "$HERE" && tar -czf mmscan_out.tar.gz mmscan_out && ls -l mmscan_out.tar.gz
