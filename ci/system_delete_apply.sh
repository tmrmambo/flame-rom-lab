#!/usr/bin/env bash
# system_delete_apply.sh <system_a.img> <precheck_report.json> <outdir>
#
# Phase 2 of analysis/reports/firmware_repack/system_partition_delete_design.md section 4:
# the actual `debugfs -w rm` deletion, generated from Phase 1's precheck_report.json
# "resolved_targets" list (the already-resolved, already-verified-to-exist paths) rather than
# re-deriving anything from the manifest again -- single source of truth.
set -uo pipefail
IMG="${1:?system_a.img required}"
REPORT="${2:?precheck_report.json required}"
OUT="${3:?outdir required}"
mkdir -p "$OUT"

TARGETS=$(python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print('\n'.join(d['resolved_targets']))" "$REPORT")
if [ -z "$TARGETS" ]; then
  echo "no resolved_targets in $REPORT -- nothing to delete, treating as a failure (should never be empty at this point)"
  exit 1
fi

CMDFILE="$OUT/rm_commands.txt"
: > "$CMDFILE"
while IFS= read -r t; do
  [ -n "$t" ] && echo "rm $t" >> "$CMDFILE"
done <<< "$TARGETS"

echo "debugfs -w rm commands to run ($(wc -l < "$CMDFILE") paths):"
cat "$CMDFILE"

debugfs -w -f "$CMDFILE" "$IMG" > "$OUT/rm_log.txt" 2>&1
rc=$?
cat "$OUT/rm_log.txt"
echo "debugfs -w -f exit=$rc"

# Verify each target is actually gone (debugfs's own batch-file mode does not itself fail the
# shell exit code per-command, so check explicitly rather than trust $rc alone).
FAILED=0
while IFS= read -r t; do
  [ -z "$t" ] && continue
  st=$(debugfs -R "stat $t" "$IMG" 2>&1)
  if ! echo "$st" | grep -q "File not found"; then
    echo "STILL PRESENT after rm: $t"
    FAILED=1
  fi
done <<< "$TARGETS"

if [ "$FAILED" -ne 0 ]; then
  echo "one or more targets are still present after debugfs rm -- apply FAILED"
  exit 1
fi
echo "all targets confirmed absent after debugfs rm"
exit 0
