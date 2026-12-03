#!/usr/bin/env bash
# Routine sweep: mount the firmware and run ci/sweep_scan.py over every partition. usage: sweep_job.sh <firmware_url>
# The python scan has its own time budget (SWEEP_BUDGET_S, default 4800 s) and flushes its result files while it runs,
# the tar below ALWAYS happens, so even a stopped scan yields an artifact.
set -uo pipefail
HERE="$PWD"; BIN="$HOME/lab-bin"; export PATH="$BIN:$PATH"
bash "$HERE/ci/prep_mount.sh" "$1" || exit 1
OUT="$HERE/sweep_out"; mkdir -p "$OUT"
ls /mnt/lab > "$OUT/partitions.txt"
export SWEEP_BUDGET_S="${SWEEP_BUDGET_S:-4800}"
timeout 6000 python3 -u "$HERE/ci/sweep_scan.py" /mnt/lab "$OUT" 2>&1 | tee "$OUT/log.txt"
echo "python exit: ${PIPESTATUS[0]}" | tee -a "$OUT/log.txt"
tar -czf "$HERE/sweep_out.tar.gz" -C "$HERE" sweep_out && ls -l "$HERE/sweep_out.tar.gz"
