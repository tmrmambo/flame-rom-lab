#!/usr/bin/env python3
"""system_delete_restore_shared.py <system_a.img> <precheck_report.json>

Phase 3 of analysis/reports/firmware_repack/system_partition_delete_design.md section 4:
repair any block `debugfs rm` incorrectly freed because it was ALSO still mapped by a
surviving (non-deleted) inode -- shared_blocks carries no on-disk reference count, so `rm`'s
blind bitmap-clear cannot tell the difference between "only the deleted files used this block"
and "a survivor still needs it". Phase 1 already identified exactly which blocks those are
(precheck_report.json's shared_with_survivor_blocks); this just re-marks each one allocated.

If shared_with_survivor_count is 0 (the expected, but empirically-checked-not-assumed, outcome
for this project's current target files), this is a deliberate no-op.
"""
import sys, json, subprocess

if len(sys.argv) != 3:
    print("usage: system_delete_restore_shared.py <system_a.img> <precheck_report.json>", file=sys.stderr)
    sys.exit(2)
img, report_path = sys.argv[1:3]
report = json.load(open(report_path))
shared = report.get("shared_with_survivor_blocks", {})

if not shared:
    print("shared_with_survivor_count == 0 -- nothing to restore, Phase 3 is a no-op")
    sys.exit(0)

failed = []
for block, survivor_inodes in shared.items():
    r = subprocess.run(["debugfs", "-w", "-R", f"setb {block}", img], capture_output=True, text=True)
    ok = r.returncode == 0
    print(f"restore block {block} (still needed by surviving inode(s) {survivor_inodes}): "
          f"setb exit={r.returncode} {(r.stdout + r.stderr).strip()}")
    if not ok:
        failed.append(block)

if failed:
    print(f"FAILED to restore {len(failed)} block(s): {failed}")
    sys.exit(1)
print(f"restored {len(shared)} block(s) that debugfs rm incorrectly freed")
sys.exit(0)
