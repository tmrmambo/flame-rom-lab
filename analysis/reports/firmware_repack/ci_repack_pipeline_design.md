# CI unpack -> inject -> repack -> re-sign pipeline — design (2026-12-25)

Status: **proposed / unreviewed design + partial scaffold. NOT triggered, NOT run.**
Scope: get the 23 already-built, already-signed replacement APKs (`analysis/BUILD_MANIFEST.md`) out of
standalone CI artifacts and into a flashable firmware image, with the whole unpack/inject/repack/sign
cycle running on the `lab.yml` GitHub Actions runner (Linux tooling the Windows dev box lacks).

## 1. Partition scheme (confirmed from what this repo already pulled)

Source: `bundle/meta/lpdump.txt`, `bundle/meta/stage_log.txt`, `bundle/avb/*.txt`, `analysis/DECISIONS.md`
update 2026-12-03i. No new device access was needed — this is all already-extracted evidence in the repo.

- **Dynamic partitions.** `super.img` is a `virtual_ab_device`, metadata v10.2, 3 metadata slots, with 8
  logical partitions in group `qti_dynamic_partitions_a` (only the `_a` slot is populated in this pull —
  `_b` extents are empty, consistent with a single-slot OTA/factory pull): `odm_a`, `product_a`, `system_a`,
  `system_dlkm_a`, `system_ext_a`, `vendor_a`, `vendor_dlkm_a`, `mi_ext_a`. This needs `lpunpack` to extract
  and `lpmake` to rebuild — confirmed by `stage_log.txt`: `"super: sparse -> raw -> lpunpack"`, `"lpunpack
  exit=0"`.
- **Container format.** `super.img` as shipped in the OTA tgz is **android-sparse**; `extract.sh` already does
  `simg2img` before `lpunpack` (raw unsparsed image is what `lpunpack`/`lpmake` want). The final flashable
  image has to go back through `img2simg` to match the stock `flash_all.sh`/fastboot expectations (that
  script flashes sparse images — see `bundle/pkg/flash_all.sh`).
- **Filesystems**, per `stage_log.txt`'s mount step and `apks_out/meta/image_facts.txt`'s `file -b` dump:
  - `system_a`: **ext4**, and per DECISIONS.md 2026-12-03i it has the `shared_blocks` feature and is
    almost full (1022 free 4K blocks). No `e2fsdroid` in CI (confirmed absent by `apks_job.sh`'s tool probe).
    This repo's existing answer for `system_a` is **not** a filesystem rebuild — it's the surgical
    block-patch method in `ci/imgtest.py` (already proven in CI run 47114682541 for the HTMLViewer pilot):
    overwrite only the file's data blocks + shrink i_size in the inode + relocate self-deduped blocks,
    verified by `e2fsck -fn` and a loop-mount readback. That method is single-file, same-size-or-smaller,
    and has already been exercised for exactly one package (HTMLViewer). It does **not** generalize cleanly
    to "inject N packages into one ext4 image" without either chaining it N times (untested) or finally
    doing a proper `mke2fs`+`e2fsdroid` rebuild (not provable without `e2fsdroid`, which CI does not have).
  - `odm_a`, `product_a`, `system_dlkm_a`, `system_ext_a`, `vendor_a`, `vendor_dlkm_a`, `mi_ext_a`: **EROFS**
    (lz4, 4K blocks per DECISIONS.md 2026-12-03i). These are fully rebuildable from an extracted tree with
    `mkfs.erofs` (already in `setup_tools.sh`'s apt list) — no roundtrip/dedup complications like ext4.

**Scope decision for this iteration:** every package in `BUILD_MANIFEST.md`'s finished-build tables lands in
`product/`, `system_ext/`, or `mi_ext/product/` — **none target `system/` or `vendor/`**. So the first
repack milestone can rebuild only the three EROFS partitions that are actually touched
(`product_a`, `system_ext_a`, `mi_ext_a`), leave `system_a` (ext4) and the untouched EROFS partitions
(`odm_a`, `system_dlkm_a`, `vendor_a`, `vendor_dlkm_a`) byte-identical, and skip the ext4 rebuild problem
entirely for now. This is the "flat partitions, reduced scope" option the task allows — applied to "only
the 3 dynamic partitions that changed" rather than "only non-dynamic partitions" (this device has no flat
partitions; everything except boot/vendor_boot/dtbo/vbmeta/recovery lives in `super.img`).

## 2. Toolchain feasibility verdict: **yes, and already proven in this repo's own CI**

`ci/setup_tools.sh` (used by every existing `lab.yml` job) already installs, on bog-standard `ubuntu-latest`:

| need | tool | source | status |
|---|---|---|---|
| sparse <-> raw | `img2simg`/`simg2img` | apt `android-sdk-libsparse-utils` | already used by `extract.sh`/`prep_mount.sh` |
| dynamic partition unpack | `lpunpack`, `lpdumps` | prebuilt (Rprop/aosp15_partition_tools release) | already used, `lpunpack exit=0` seen in `stage_log.txt` |
| dynamic partition repack | `lpmake`, `lpadd` | same prebuilt release | **fetched but not yet invoked anywhere in this repo** |
| EROFS unpack/inspect | `fsck.erofs`, `dump.erofs` | apt `erofs-utils` | already used read-only (`apks_job.sh` image_facts); `fsck.erofs --extract=<dir>` is also available in this erofs-utils build for a full tree dump without mounting |
| EROFS rebuild | `mkfs.erofs` | apt `erofs-utils` | **fetched but not yet invoked anywhere in this repo** (DECISIONS.md 2026-12-03i: "tool exists in CI") |
| ext4 inspect/patch | `debugfs`, `e2fsck`, `dumpe2fs`, `tune2fs` | preinstalled on ubuntu-latest | proven (imgtest.py) |
| ext4 full rebuild | `mke2fs` + `e2fsdroid` | apt | `mke2fs` present, **`e2fsdroid` confirmed absent** — this is the one real toolchain gap, and it only matters if/when a `system/`-partition package needs injecting |
| AVB sign/flag | `avbtool.py` (v1.3.0-compatible, AOSP `external/avb` HEAD) | googlesource raw fetch | already used read-only (`info_image` in `extract.sh`); `make_vbmeta_image` not yet invoked |
| APK re-signing | `apksigner`/local key | repo's own `ci/patch_apk.py`/`patch_apk_override.py` on Windows | out of scope here — APKs already arrive pre-signed per BUILD_MANIFEST.md |

Verdict: every tool the repack job needs is either already fetched by `setup_tools.sh` or a documented apt
package on `ubuntu-latest`, **except** `e2fsdroid`, which is not needed for the reduced (EROFS-only) scope.
No new external dependency has to be invented.

## 3. AVB verification-disable approach — confirmed for this device

Evidence (`bundle/avb/vbmeta.txt`, `vbmeta_system.txt`, `product_a.txt`, `system_a.txt`):

- `avbtool` release string on every descriptor: **`avbtool 1.3.0`**, `Algorithm: SHA256_RSA2048`,
  `Minimum libavb version: 1.0`. Standard AOSP AVB, nothing custom.
- Top-level `vbmeta` chains `recovery` (RI loc 1) and `vbmeta_system` (RI loc 2) via Chain Partition
  descriptors, and directly hashtree-protects `mi_ext`, `odm`, `system_dlkm`, `vendor`, `vendor_dlkm`.
- `vbmeta_system` (chained, RI loc 0 inside its own image / loc 2 as seen from the top) directly
  hashtree-protects `product`, `system`, `system_ext`.
- Every modified partition in this iteration (`product`, `system_ext`, `mi_ext`) is covered either by
  `vbmeta_system`'s hashtree descriptors (`product`, `system_ext`) or by the top `vbmeta`'s own hashtree
  descriptors (`mi_ext`).

Because libavb's verification walk starts at the top-level `vbmeta` and a top-level
`AVB_VBMETA_IMAGE_FLAGS_VERIFICATION_DISABLED` (bit 0x2) flag short-circuits the *entire* chain — it never
descends into `vbmeta_system` or evaluates any hashtree descriptor — flashing a `vbmeta.img` built with
`--flags 3` (0x1 hashtree-disabled | 0x2 verification-disabled) and **no signing key** (unsigned /
`Algorithm: NONE`, same as every rooting/custom-ROM "disable AVB" vbmeta, including Magisk's) is sufficient
regardless of which of the three descriptor sets changed. This needs no original Xiaomi signing key because
disabling verification removes the need to prove anything cryptographically — it is specifically the
documented `avbtool make_vbmeta_image --flags 3` recipe, valid because this device's bootloader is already
unlocked (the one precondition AVB-disable always has). This matches and extends the decision already made
and partially exercised for the HTMLViewer pilot in `analysis/DECISIONS.md` ("2026-12-03 j", "owner: OK to
flash vbmeta with verification disabled (bootloader is unlocked)"; "2026-12-03 k": "owner OK: flash vbmeta +
vbmeta_system with verity and verification disabled").

Plan: produce **both** a disabled `vbmeta.img` and a disabled `vbmeta_system.img` (flags=3, unsigned), to
match the owner's already-approved pilot decision exactly rather than relying on the top-level short-circuit
alone. `boot`, `dtbo`, `vendor_boot`, `recovery` stay byte-identical to stock, so their hash descriptors in
the disabled `vbmeta` are irrelevant once verification is off.

## 4. Proposed new job: `mode=repack`

Added to `.github/workflows/lab.yml` as a new job (pattern copied from the existing `apks`/`imgtest` jobs:
checkout, `free_space.sh`, `setup_tools.sh`, one job script, upload-artifact). See the "what changed" section
below for the exact diff. The workflow's `mode` input description was extended to mention `repack`.

New script: `ci/repack_job.sh` (added, **not wired to run automatically** — only reachable via
`workflow_dispatch` with `mode=repack`, which nobody has triggered).

Steps implemented in the scaffold:
1. Download firmware tgz, extract `images/super.img`, `simg2img` -> `lpunpack` into `$W/parts` (same as
   `prep_mount.sh`, but this job does NOT mount read-only — it needs the raw `*_a.img` files to rebuild).
2. For each of `product_a`, `system_ext_a`, `mi_ext_a`: full-tree extract via
   `fsck.erofs --extract=$W/extract/<part> $W/parts/<part>_a.img` (no loop mount/root needed for this step).
3. Fetch the finished APKs and overwrite them at their manifest path inside the extracted tree, preserving
   the original file's mode bits (`chmod --reference`) — **acquisition source is a TODO, see open item below**.
4. Rebuild each touched EROFS tree with `mkfs.erofs -zlz4 -T <mtime> --file-contexts <ctx> <new.img> <tree>`,
   using the SELinux file_contexts already pulled into `apks_out/meta/ctx/` by the existing `apks` job, so
   labels match stock. **Flagged TODO:** the exact flags to reproduce the original "lz4, 4K blocks, 0padding"
   layout bit-for-bit are not re-derived here (not necessary for correctness, only for minimizing image diff
   size) — the scaffold uses the documented defaults and notes where to tighten this after a first real run.
5. Replace only `product_a.img`/`system_ext_a.img`/`mi_ext_a.img` in `$W/parts`; every other `*_a.img`
   (`odm_a`, `system_a`, `system_dlkm_a`, `vendor_a`, `vendor_dlkm_a`) is carried through unchanged.
6. `lpmake` a new `super.raw` reusing the group layout read back from `lpdumps` on the *original* `super.raw`
   (same partition names/groups/attributes, new sizes only for the 3 rebuilt images) — **flagged TODO:** this
   command is written out as a concrete template with the real group/partition names and the real metadata
   size/slot-count from `bundle/meta/lpdump.txt`, but the exact arithmetic for whether the 3 new image sizes
   still fit inside `qti_dynamic_partitions_a`'s 7715422208-byte budget needs to be checked against the real
   rebuilt sizes at run time, not assumed — the script computes and asserts this instead of hard-coding it.
7. `img2simg` the new `super.raw` back to sparse (to match `flash_all.sh`'s fastboot expectations).
8. `avbtool make_vbmeta_image --flags 3 --padding_size 4096 -o vbmeta_new.img` and the same for
   `vbmeta_system_new.img` (no `--chain_partition`, no keys — see section 3).
9. **TODO placeholder step, intentionally a no-op:** a clearly marked step for the `product/etc/build.prop`
   line edit and the `/vendor/etc/thermal-*.conf` edits. `analysis/PERF_BASELINE_DRAFT.md` is still "调查/草案,
   未执行任何改动" (investigation/draft, no changes executed) as of its latest update, so this job must not
   guess at those edits. The step just echoes which files *would* be touched and exits 0, so wiring the real
   edit in later is a one-line change once PERF_BASELINE_DRAFT reaches a decision.
10. Package `super.img` (sparse), `vbmeta.img`, `vbmeta_system.img`, and a short flashing README (explicitly
    stating verification is disabled and why) as one artifact, `repack_out.tar.gz`, retention 3 days.

## Open items / explicit non-goals of this iteration

1. **APK acquisition is unresolved and is the actual blocker to a real run.** `BUILD_MANIFEST.md` says the
   23 finished APKs are "Built by `ci\build_all.py`" / "`ci\patch_apk_override.py`" — both invoked with a
   Windows path separator, i.e. run **locally on the Windows dev box**, not in any `lab.yml` job. Only one
   package (`com.android.htmlviewer`, the pilot) has a known public distribution point
   (`pilot-htmlviewer-1` GitHub release, used by the existing `imgtest` job). The other 22 are not known to be
   published anywhere `repack_job.sh` could fetch them from inside the sandboxed CI runner. `repack_job.sh`
   is scaffolded to read a manifest file, `analysis/repack_manifest.tsv` (partition, in-partition path,
   `source_url` column), added alongside it in this change — **but every `source_url` cell is `TODO`**. A
   real run needs either (a) a GitHub Release per package (same pattern as the pilot) or (b) a new CI job
   that re-runs `build_all.py`/`patch_apk_override.py` equivalents on Linux and uploads one combined
   artifact. Neither is decided here; this is a decision for the next planning pass, not a thing this change
   should guess at.
2. **`system_a` (ext4) stays out of scope** this iteration — see section 1. If a future package needs to land
   in `system/`, this job needs either an `e2fsdroid` source build or N chained applications of the
   `imgtest.py` block-patch method (untested for N>1).
3. **`lpmake`'s exact exit-size fit** is asserted at run time, not pre-computed, because the 3 rebuilt EROFS
   images' sizes depend on `mkfs.erofs`'s own packing, which this design doc did not run.
4. **Nothing in this scaffold has been executed.** No CI run was triggered, no key was touched.

## What was added to `.github/workflows/lab.yml`

- `inputs.mode` description extended to list `repack`.
- New job `repack` (`if: ${{ inputs.mode == 'repack' }}`), copied from the `apks`/`imgtest` job pattern:
  checkout -> `free_space.sh` -> `setup_tools.sh` -> `ci/repack_job.sh "$URL"` -> upload-artifact
  `repack_out.tar.gz`, retention-days 3, `if: always()`.
- No existing job was changed or removed.

New files: `ci/repack_job.sh`, `analysis/repack_manifest.tsv`, this document.
