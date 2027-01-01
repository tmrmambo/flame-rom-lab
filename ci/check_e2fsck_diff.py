#!/usr/bin/env python3
"""check_e2fsck_diff.py <e2fsck_before.txt> <e2fsck_after.txt>

Phase 4 verification gate for the ext4 `system`-partition debugfs deletion
(analysis/reports/firmware_repack/system_partition_delete_design.md section 4). Deliberately
stricter than the HTMLViewer precedent's advisory-only single i_size remark: every NEW line
that appears in the after-edit e2fsck -fn output and was not already present before the edit
must be individually accounted for. Only two kinds of new line are allowed -- the summary
counters e2fsck always recomputes, which necessarily change after any deletion:
  "Free blocks count wrong ..."
  "Free inodes count wrong ..."
Any other new line (block/inode bitmap differences, directory-entry or link-count complaints,
anything under Pass 3/Pass 4, or any line containing "multiply-claimed"/"multiply claimed") is
treated as evidence of real filesystem corruption and fails this gate (exit 1) -- the repack
pipeline's later steps (lpmake, etc.) must not run if this fails.
"""
import sys, re

if len(sys.argv) != 3:
    print("usage: check_e2fsck_diff.py <before.txt> <after.txt>", file=sys.stderr)
    sys.exit(2)
before_path, after_path = sys.argv[1:3]
before_lines = set(l.rstrip("\n") for l in open(before_path, encoding="utf-8", errors="replace"))
after_lines = [l.rstrip("\n") for l in open(after_path, encoding="utf-8", errors="replace")]

ALLOWED_PATTERNS = [
    re.compile(r"Free blocks count wrong", re.I),
    re.compile(r"Free inodes count wrong", re.I),
    # e2fsck's own standard completion summary line, printed at the end of EVERY run (clean or
    # not) -- e.g. "/: 4376/4576 files (4.8% non-contiguous), 332267/336264 blocks". Its numbers
    # necessarily change after any deletion (fewer used inodes/blocks) -- this is not a "finding",
    # it is e2fsck reporting current usage, the ext4 equivalent of `df`. Real first-run evidence
    # (2027-01-01, repack run 53117266695) showed this exact line tripping the naive allowlist
    # below (which only recognized the superblock-mismatch "count wrong" wording) and failing the
    # gate on an otherwise fully clean run -- fixed here rather than loosening the gate generally.
    re.compile(r"^\S+:\s+\d+/\d+\s+files\s*\([^)]*\),\s*\d+/\d+\s+blocks\s*$"),
]

new_lines = [l for l in after_lines if l not in before_lines and l.strip()]
unexplained = [l for l in new_lines if not any(p.search(l) for p in ALLOWED_PATTERNS)]

print(f"{len(new_lines)} new line(s) in after-edit e2fsck output vs. before:")
for l in new_lines:
    tag = "ALLOWED" if l not in unexplained else "UNEXPLAINED"
    print(f"  [{tag}] {l}")

if unexplained:
    print(f"\nFAILED: {len(unexplained)} unexplained new e2fsck finding(s) -- treat as real filesystem "
          f"corruption, do not proceed to lpmake/further repack steps.")
    sys.exit(1)

print("\nOK: every new e2fsck line is an allowed free-blocks/free-inodes summary-counter change.")
sys.exit(0)
