#!/usr/bin/env python3
"""system_delete_check.py <system_a.img> <repack_remove_manifest.tsv> <outdir>

Phase 1 (READ-ONLY pre-check) of the ext4 `system`-partition deletion design in
analysis/reports/firmware_repack/system_partition_delete_design.md section 4.
Reuses the same inode/extent-reading approach already proven by ci/imgtest.py
(the HTMLViewer write-back tool): debugfs stat/ex, plus a brute-force sweep of
every inode in the filesystem -- ext4's shared_blocks feature carries NO
on-disk reference-count metadata, so there is no shortcut to "is this block
still needed by a surviving file" other than checking every other inode's own
extent map (same reasoning ci/imgtest.py already documents for its own
self-dedup / other-inode checks).

Reads ONLY the rows whose partition column is exactly "system" from the given
remove-manifest TSV (repack_job.sh's step 4b already handles every other
partition via the EROFS extract+rm-f+rebuild cycle; system has none of that).

Also resolves, empirically rather than assumed, whether the manifest's paths
need a leading "/system" segment: this project's own system_a.img has been
shown (ci/imgtest_job.sh, analysis/DECISIONS.md 2026-12-03 k) to have an
image-internal root that itself contains a "system/" directory (unlike
product/system_ext/mi_ext, whose EROFS roots do NOT repeat the partition name)
-- but the remove-manifest rows for `system` were written without directly
re-checking that against a real debugfs session, so this script checks rather
than assumes.

Writes <outdir>/precheck_report.json. Exit 0 unless verdict == "BLOCKED" (exit 1).
"""
import sys, os, re, subprocess, json, collections

if len(sys.argv) != 4:
    print("usage: system_delete_check.py <system_a.img> <remove_manifest.tsv> <outdir>", file=sys.stderr)
    sys.exit(2)
img, manifest, outdir = sys.argv[1:4]
os.makedirs(outdir, exist_ok=True)
EXROW = re.compile(r"\s*(\d+)/\s*(\d+)\s+\d+/\s*\d+\s+(\d+)\s*-\s*(\d+)\s+(\d+)\s*-\s*(\d+)\s+(\d+)(.*)")


def dbg(cmd):
    r = subprocess.run(["debugfs", "-R", cmd, img], capture_output=True, text=True)
    return (r.stdout or "") + (r.stderr or "")


def extents_of(path):
    rows = [EXROW.match(l) for l in dbg(f"ex {path}").split("\n")]
    rows = [m for m in rows if m]
    depth0 = all(m.group(1) == "0" and m.group(2) == "0" for m in rows)
    ex = [(int(m.group(3)), int(m.group(5)), int(m.group(7))) for m in rows if m.group(1) == m.group(2)]
    return ex, depth0


def stat_fields(path):
    st = dbg(f"stat {path}")
    if "File not found" in st or "Inode:" not in st:
        return None
    ino = int(re.search(r"Inode:\s*(\d+)", st).group(1))
    links_m = re.search(r"Links:\s*(\d+)", st)
    links = int(links_m.group(1)) if links_m else None
    size_m = re.search(r"Size:\s*(\d+)", st)
    size = int(size_m.group(1)) if size_m else None
    return ino, links, size


report = {"targets": [], "abort": False, "abort_reasons": [], "img": img, "manifest": manifest}

raw_targets = []
with open(manifest, encoding="utf-8") as f:
    for line in f:
        line = line.rstrip("\n")
        if not line or line.lstrip().startswith("#"):
            continue
        cols = line.split("\t")
        if len(cols) < 2:
            continue
        part, path = cols[0], cols[1]
        if part == "partition" or part != "system":
            continue
        raw_targets.append(path)

report["manifest_rows_found"] = len(raw_targets)
report["raw_targets"] = raw_targets


def _abort(reason):
    report["abort"] = True
    report["abort_reasons"].append(reason)
    report["verdict"] = "BLOCKED"
    json.dump(report, open(os.path.join(outdir, "precheck_report.json"), "w"), indent=1)
    print("BLOCKED:", reason)
    sys.exit(1)


if not raw_targets:
    _abort("no system-partition rows found in remove manifest -- nothing to check, treat as BLOCKED rather than silently no-op")

# ---- Phase 1a: resolve the real path-prefix convention empirically (see module docstring).
def hits_for(prefix):
    return sum(1 for p in raw_targets if stat_fields(prefix + p) is not None)


hits_plain = hits_for("")
hits_system = hits_for("/system")
report["prefix_probe"] = {"plain_hits": hits_plain, "system_prefix_hits": hits_system, "of": len(raw_targets)}

if hits_system == len(raw_targets) and hits_plain < len(raw_targets):
    prefix = "/system"
elif hits_plain == len(raw_targets) and hits_system < len(raw_targets):
    prefix = ""
elif hits_plain == len(raw_targets) and hits_system == len(raw_targets):
    prefix = ""
    report["abort_reasons"].append(
        "NOTE (not fatal): both plain and /system-prefixed paths resolved for all targets -- "
        "using plain (matches the manifest's literal text) but this is unexpected, flagging for human review"
    )
else:
    _abort(
        f"could not find ONE consistent path prefix for all {len(raw_targets)} manifest rows "
        f"(plain hits={hits_plain}, /system-prefix hits={hits_system} out of {len(raw_targets)}) -- "
        f"the remove-manifest's `system` rows and the real image layout have diverged; needs human review "
        f"before any debugfs -w write, not a guess"
    )

report["resolved_prefix"] = prefix
targets = [prefix + p for p in raw_targets]
report["resolved_targets"] = targets
print(f"resolved path prefix: {prefix!r} ({hits_plain} plain hits, {hits_system} /system-prefix hits, "
      f"{len(raw_targets)} targets)")

# ---- Phase 1b: per-target stat + extent map
target_inodes = {}
for path in targets:
    sf = stat_fields(path)
    if sf is None:
        report["abort"] = True
        report["abort_reasons"].append(f"{path}: stat FAILED -- manifest vs. real tree have diverged")
        continue
    ino, links, size = sf
    if links != 1:
        report["abort"] = True
        report["abort_reasons"].append(
            f"{path}: inode {ino} has Links={links}, not 1 -- unexpected hard link, 'rm' would only drop "
            f"one reference and NOT deallocate; needs human review before proceeding"
        )
    ex, depth0 = extents_of(path)
    if not depth0:
        report["abort"] = True
        report["abort_reasons"].append(f"{path}: extent tree depth != 0 -- not the simple case this check assumes")
    target_inodes[ino] = {"path": path, "extents": ex, "size": size, "links": links}
    report["targets"].append({"path": path, "inode": ino, "links": links, "size": size, "extents": ex})

if report["abort"]:
    report["verdict"] = "BLOCKED"
    json.dump(report, open(os.path.join(outdir, "precheck_report.json"), "w"), indent=1)
    print("BLOCKED:", "; ".join(report["abort_reasons"]))
    sys.exit(1)

# ---- Phase 1c: brute-force sweep of every inode's extent map, to find any physical block a
# target file maps that is ALSO mapped by a surviving (non-deleted) inode. shared_blocks has no
# on-disk reference count, so this is the only way to know -- same method ci/imgtest.py already
# uses for its own self-dedup / other-inode checks.
h = dbg("show_super_stats -h")
m = re.search(r"Inode count:\s*(\d+)", h)
if not m:
    _abort("could not read inode count from 'show_super_stats -h' -- cannot run the required all-inodes sweep")
n_inodes = int(m.group(1))

target_phys = collections.defaultdict(set)
for ino, info in target_inodes.items():
    for ls, ps, ln in info["extents"]:
        for j in range(ln):
            target_phys[ps + j].add(ino)
all_target_blocks = set(target_phys)
if not all_target_blocks:
    report["shared_with_survivor_blocks"] = {}
    report["shared_with_survivor_count"] = 0
else:
    lo, hi = min(all_target_blocks), max(all_target_blocks)
    cmds_path = os.path.join(outdir, "ex_all.cmd")
    with open(cmds_path, "w") as f:
        f.write("\n".join(f"ex <{i}>" for i in range(1, n_inodes + 1)) + "\n")
    sweep = subprocess.run(["debugfs", "-f", cmds_path, img], capture_output=True, text=True).stdout
    sec, cur = {}, None
    for l in sweep.split("\n"):
        mm = re.match(r"debugfs:\s+ex <(\d+)>", l)
        if mm:
            cur = int(mm.group(1))
            sec[cur] = []
        elif cur is not None:
            sec[cur].append(l)
    owners = collections.defaultdict(set)
    for i, lines in sec.items():
        for l in lines:
            mm = EXROW.match(l)
            if mm and mm.group(1) == mm.group(2):
                ps, ln = int(mm.group(5)), int(mm.group(7))
                for b in range(max(ps, lo), min(ps + ln, hi + 1)):
                    if b in all_target_blocks:
                        owners[b].add(i)
    shared_with_survivor = {}
    for b, ino_set in owners.items():
        survivors = sorted(i for i in ino_set if i not in target_inodes)
        if survivors:
            shared_with_survivor[b] = survivors
    report["shared_with_survivor_blocks"] = shared_with_survivor
    report["shared_with_survivor_count"] = len(shared_with_survivor)
    try:
        os.remove(cmds_path)
    except OSError:
        pass

report["verdict"] = "OK_WITH_RESTORE_LIST"
json.dump(report, open(os.path.join(outdir, "precheck_report.json"), "w"), indent=1)
print(f"OK: {len(targets)} targets, shared_with_survivor_count={report['shared_with_survivor_count']}")
sys.exit(0)
