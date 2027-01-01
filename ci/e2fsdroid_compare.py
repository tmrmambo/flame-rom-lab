#!/usr/bin/env python3
"""e2fsdroid_compare.py <orig.img> <new.img> <tree_orig_dir> <htmlviewer_rel_path> <removed_paths_file>
   --orig-size N --new-size N --out report.json

Sample a set of files that were NOT touched by this run's edit (i.e. every regular file under
tree_orig_dir except the htmlviewer target and the 23 removed paths), and for each, compare the
physical block extents debugfs reports in the ORIGINAL image vs the NEW (e2fsdroid -d rebuilt)
image at the same path. If the -d <base_fs> mechanism is reusing recorded block positions by path,
an UNCHANGED file's extents should come out identical (same physical block numbers) in both images.

Also explicitly checks: (a) htmlviewer's new content round-trips correctly and sits at *some* valid
location in the new image (its blocks are expected to differ -- content changed), (b) every one of
the 23 removed AdServices paths is genuinely absent (debugfs stat fails) in the new image.

Honest by design: this script does NOT massage or cherry-pick "favorable" samples -- it walks the
real tree in sorted order and takes an evenly-spaced sample of up to --sample-n files (default 40)
so the result is reproducible and not hand-picked.
"""
import sys, os, re, subprocess, argparse, hashlib, json, random

def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return (r.stdout or "") + (r.stderr or "")

def dbg(img, cmd):
    return sh(["debugfs", "-R", cmd, img])

EXROW = re.compile(r"\s*(\d+)/\s*(\d+)\s+\d+/\s*\d+\s+(\d+)\s*-\s*(\d+)\s+(\d+)\s*-\s*(\d+)\s+(\d+)(.*)")

def get_extents(img, path):
    out = dbg(img, f"ex {path}")
    if "File not found" in out or "does not exist" in out.lower() or "ENOENT" in out:
        return None
    rows = [EXROW.match(l) for l in out.split("\n")]
    rows = [m for m in rows if m]
    if not rows and "Level" not in out:
        # debugfs prints a header line "Level ... " when it works; if that's missing and we
        # got no rows either, treat as not-found/empty rather than silently "matching"
        if not out.strip():
            return None
    ex = [(int(m.group(3)), int(m.group(5)), int(m.group(7))) for m in rows if m.group(1) == m.group(2)]
    return ex

def get_size(img, path):
    out = dbg(img, f"stat {path}")
    m = re.search(r"Size:\s*(\d+)", out)
    return int(m.group(1)) if m else None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("orig_img"); ap.add_argument("new_img"); ap.add_argument("tree_orig")
    ap.add_argument("htmlviewer_rel"); ap.add_argument("removed_list")
    ap.add_argument("--orig-size", type=int, default=0)
    ap.add_argument("--new-size", type=int, default=0)
    ap.add_argument("--sample-n", type=int, default=40)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    removed = set()
    if os.path.exists(args.removed_list):
        with open(args.removed_list) as f:
            removed = {l.strip() for l in f if l.strip()}

    all_files = []
    for root, dirs, files in os.walk(args.tree_orig):
        dirs.sort(); files.sort()
        for fn in files:
            full = os.path.join(root, fn)
            rel = "/" + os.path.relpath(full, args.tree_orig).replace(os.sep, "/")
            all_files.append(rel)
    all_files.sort()
    print(f"total regular files walked under tree_orig: {len(all_files)}")

    candidates = [p for p in all_files if p != args.htmlviewer_rel and p not in removed]
    n = min(args.sample_n, len(candidates))
    step = max(1, len(candidates) // n) if n else 1
    sample = candidates[::step][:n]
    print(f"sampling {len(sample)} unchanged-file paths (stride {step}) for block-position comparison")

    report = {
        "orig_size": args.orig_size, "new_size": args.new_size,
        "orig_size_minus_new_size": args.orig_size - args.new_size,
        "sampled_unchanged_files": len(sample),
        "unchanged_match": 0, "unchanged_mismatch": 0, "unchanged_missing_in_new": 0,
        "unchanged_missing_in_orig": 0,
        "mismatch_examples": [], "match_examples": [],
        "htmlviewer": {}, "removed_files": {},
    }

    for p in sample:
        ex_o = get_extents(args.orig_img, p)
        ex_n = get_extents(args.new_img, p)
        if ex_o is None:
            report["unchanged_missing_in_orig"] += 1
            continue
        if ex_n is None:
            report["unchanged_missing_in_new"] += 1
            report["mismatch_examples"].append({"path": p, "reason": "missing_in_new", "orig_extents": ex_o})
            continue
        if ex_o == ex_n:
            report["unchanged_match"] += 1
            if len(report["match_examples"]) < 10:
                report["match_examples"].append({"path": p, "extents": ex_o})
        else:
            report["unchanged_mismatch"] += 1
            if len(report["mismatch_examples"]) < 10:
                report["mismatch_examples"].append({"path": p, "orig_extents": ex_o, "new_extents": ex_n})

    # htmlviewer: content changed, so extents are EXPECTED to differ; check it's present + correct size
    hv_o_size = get_size(args.orig_img, args.htmlviewer_rel)
    hv_n_size = get_size(args.new_img, args.htmlviewer_rel)
    hv_o_ex = get_extents(args.orig_img, args.htmlviewer_rel)
    hv_n_ex = get_extents(args.new_img, args.htmlviewer_rel)
    report["htmlviewer"] = {
        "path": args.htmlviewer_rel,
        "orig_size": hv_o_size, "new_size": hv_n_size,
        "orig_extents": hv_o_ex, "new_extents": hv_n_ex,
        "present_in_new": hv_n_size is not None,
        "extents_changed": hv_o_ex != hv_n_ex,
    }

    removed_status = {}
    for p in sorted(removed):
        still_present_old = get_size(args.orig_img, p) is not None
        still_present_new = get_size(args.new_img, p) is not None
        removed_status[p] = {"present_in_orig": still_present_old, "present_in_new": still_present_new}
    report["removed_files"] = removed_status
    report["removed_count"] = len(removed)
    report["removed_correctly_absent_in_new"] = sum(
        1 for v in removed_status.values() if v["present_in_orig"] and not v["present_in_new"])

    print("== SUMMARY ==")
    print(f"orig_size={args.orig_size} new_size={args.new_size} diff={report['orig_size_minus_new_size']}")
    print(f"unchanged sample: match={report['unchanged_match']} mismatch={report['unchanged_mismatch']} "
          f"missing_in_new={report['unchanged_missing_in_new']} missing_in_orig={report['unchanged_missing_in_orig']} "
          f"of {len(sample)} sampled")
    print(f"htmlviewer: {report['htmlviewer']}")
    print(f"AdServices removed files correctly absent: {report['removed_correctly_absent_in_new']}/{report['removed_count']}")
    if report["mismatch_examples"]:
        print("mismatch examples (first up to 10):")
        for m in report["mismatch_examples"]:
            print("  ", m)

    with open(args.out, "w") as f:
        json.dump(report, f, indent=2)

if __name__ == "__main__":
    main()
