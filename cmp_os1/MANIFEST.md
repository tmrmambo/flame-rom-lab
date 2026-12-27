# cmp_os1/ — HyperOS1 OS1.0.2.0.UGUINXM (Android 14, 2024-12-16) comparison pull

Side-by-side comparison extraction for `analysis/reports/firmware_repack/setup_wizard_unsupported_software_check.md`
section 13. This firmware is NOT this project's main target (that remains OS3.0.303.0.WGUINXM, unchanged in
`bundle/`, `jadx_src/`, `apks_out/`, `out/`). Nothing in this file/folder replaces or modifies any existing
project artifact.

## Source

- Local file (never modified/uploaded): `C:\Users\mujica\Pictures\flame\flame_in_global_images_OS1.0.2.0.UGUINXM_20241216.0000.00_14.0_in_efb97b7c6e.tgz`
  (5,881,793,361 bytes, matches the published MD5 `efb97b7c6e5c186d5823582082b7d482` per xmfirmwareupdater.com).
- Public OTA URL used by CI (verified byte-identical to the local file via `curl -sI` before use, `Content-Length: 5881793361`):
  `https://bkt-sgp-miui-ota-update-alisgp.oss-ap-southeast-1.aliyuncs.com/OS1.0.2.0.UGUINXM/flame_in_global_images_OS1.0.2.0.UGUINXM_20241216.0000.00_14.0_in_efb97b7c6e.tgz`
- Pulled via this repo's own unmodified CI: `gh workflow run lab.yml -f mode=apks -f firmware_url="<above URL>"`,
  run id `52066339341` (apks job, 5m58s), using `ci/apks_job.sh` + `ci/prep_mount.sh` exactly as committed —
  no CI script, workflow file, or `analysis/apks_list.txt` entry was changed.

## Files extracted (of `analysis/apks_list.txt`'s ~38 entries; only these two were needed for this comparison)

| file | partition path | bytes | sha256 |
|---|---|---|---|
| Provision.apk | `system_ext/priv-app/Provision/Provision.apk` | 17,694,960 | `0e0626c378714fe0710d4d8618d2aa056e29665fde08634b60b68056d66fda1c` |
| miui-services.jar | `system_ext/framework/miui-services.jar` | 7,978,423 | `82121f02dbce90824de97ac58f85b624563f832d3c3afcfa8bcd33d6d3d6f287` |

Full CI log of the pull (all `copied`/`MISSING` lines for every `apks_list.txt` entry against this older build):
`cmp_os1/apks_job_log.txt`.

## Decompile

Both run with the project's local jadx (`tools/jadx`, bundled `tools/jre17`), **with resources** (no `--no-res`,
same override this report's sections 2/6 already needed):

- `cmp_os1/jadx_src/com.android.provision.os1.withres/` — jadx exit code 3 ("finished with errors", normal for
  jadx on a large obfuscated APK; same status code sections 6/8 already treat as expected). 3,828 classes /
  27,742 methods loaded.
- `cmp_os1/jadx_src/miui-services.os1/` — jadx exit code 3, same reason. 5,056 classes / 36,481 methods loaded.

## Incident note (see report §13.1 for full account)

`ci/fetch_art.ps1`'s artifact-tar extraction (`tar -xzf ... -C .`) is hard-coded to the repo root regardless of its
`-Dest` parameter. Using it to fetch this OS1 artifact briefly overwrote the existing (gitignored, uncommitted)
`apks_out/` working tree with this OS1 pull's same-path files. Caught immediately; the OS1 files were copied out to
`cmp_os1/apks_out_os1/` before anything else happened, then `apks_out/` was restored by re-running `mode=apks` with
the original OS3 `firmware_url` (run `52067161549`) and re-extracting that artifact — verified restored by
`apks_out/apk/system_ext/framework/miui-services.jar` being back to 12,585,410 bytes, matching
`analysis/BUILD_MANIFEST.md:52`'s recorded original size.

## Not committed

`cmp_os1/apks_out_os1/` (raw pulled APK/JAR, ~25MB) and `cmp_os1/jadx_src/` (full decompile trees, large) are
local-only, matching this repo's "CI scripts and recipes only. No firmware is stored in this repository" rule and
the existing `apks_out/`/`jadx_src/` `.gitignore` precedent. Only this manifest and the report section are tracked.

## Update 2026-12-27: full 7-partition extraction + whole-firmware byte scan (report §14)

Two more CI runs against the same OS1.0.2.0 URL above, this time covering the **entire** firmware, not just the
two files above:

- `mode=extract` (unmodified, `ci/extract.sh`, `main` branch), run `52117946544` → `cmp_os1/bundle_os1/`
  (not committed, ~58MB text/manifest tree — all 7 partitions: `mi_ext`/`odm`/`product`/`system`/`system_ext`/
  `vendor`/`vendor_dlkm`, 13,089 filesystem entries, 394 APKs + 207 JARs + 464 ELF binaries inventoried).
- `mode=mmscan2` (temporary scratch branch `os1-mmscan-ext-tmp`, containing only `ci/mmscan2.py`/
  `ci/mmscan2_job.sh` — a copy of `ci/mmscan.py`/`ci/mmscan_job.sh` with 9 extra patterns added; deleted,
  locally and on `origin`, right after this one run, never merged to `main`), run `52117932364` →
  `cmp_os1/mmscan2_out/hits.tsv`/`summary.txt` (**committed**, small/non-binary — 10,057 scanned items across all
  7 partitions, full per-hit accounting in report §14.3).

See report §14 for the full account, the exact pattern list, and the verdict (no new trigger found).
