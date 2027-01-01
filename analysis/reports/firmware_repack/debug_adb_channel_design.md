# Debug-unlock adb channel for the AP-part repack: design + research log

Status: **research + design only, nothing flashed.** Boot-chain ramdisk unpack was re-run for real
(locally, against a freshly downloaded firmware tgz) and the mechanism is grounded directly in AOSP
source read in this session, not assumed from memory or from a third party's summary. No new binary
artifact (patched `vendor_boot.img`) was built; building one, re-signing it, and booting a real device
are explicitly left as the next, unverified step (task instruction: design-stage is the deliverable).

## 0. What was asked

Owner wants two things, both binding, not exploratory:
1. A **debug variant** of the AP-part firmware that lets `adb` connect to a freshly-flashed device
   without tapping "Allow USB debugging" on the phone screen — so a post-flash boot failure can still be
   inspected over `adb` even if the UI never comes up far enough to tap that dialog.
2. That debug capability must be **fully absent, byte-for-byte, from the build that actually ships** —
   two distinguishable build outputs, produced by one pipeline with no hand-edit-and-revert step.

## 1. boot.img's own ramdisk: re-unpacked for real, confirmed genuinely empty

`ci/boot_only.sh`'s prior CI run left `bundle_boot/boot_parts.txt` showing `ramdisk` at **0 bytes** and no
text files extracted from it — the open question for this session was whether that was a real finding or
an artifact of something going wrong in that CI run (missing tool, wrong cpio/lz4 branch, etc.).

**Re-run locally on DESKTOP-EEP8ODE, independently, to settle it:**
- No cached copy of the firmware tgz existed on this machine (confirmed: searched the whole repo root for
  `flame_in_global_images_OS3*`, zero matches), and no tool chain (`python3`, `curl`, `tar`, `aria2c`,
  `7z`) was on `PATH` under those names. However `py` (the Python launcher) **is** installed at
  `C:\Windows\py.exe` / `C:\Program Files\Python314`, so the real blocker was only "no downloader/tar/cpio
  binary", not "no Python" — solvable in pure Python without installing anything.
- Downloaded the firmware tgz for real from the URL in `.github/workflows/lab.yml`
  (`https://bkt-sgp-miui-ota-update-alisgp.oss-ap-southeast-1.aliyuncs.com/OS3.0.303.0.WGUINXM/flame_in_global_images_OS3.0.303.0.WGUINXM_20261010.0000.00_16.0_in_a8222f7a67.tgz`,
  confirmed 6,559,454,050 bytes via a HEAD request). Rather than writing the whole 6.5 GB to disk first
  (slow, and this machine has no `tar`), streamed the gzip'd tar directly into Python's `tarfile` module
  (`tarfile.open(fileobj=<streaming HTTP response>, mode="r|gz")`), matched on `images/boot.img`,
  `images/vendor_boot.img`, `images/dtbo.img`, and stopped reading the stream the instant all three were
  seen (they happened to all sit within the first ~6.46 GB of the member-ordered stream; the link ran at
  ~110 MB/s, so the whole pull to "all three found" took 61 seconds — worth recording because it means
  re-running this for real in CI or again locally is cheap, not a multi-hour blocker).
- Fetched Google's real `unpack_bootimg.py` from
  `https://android.googlesource.com/platform/system/tools/mkbootimg/+/refs/heads/main/unpack_bootimg.py`
  (same tool `ci/boot_only.sh` uses) and ran it, unmodified, against the freshly-downloaded local
  `images/boot.img`:

  ```
  --header_version 4 --kernel 'ci_local\bi_boot\kernel' --ramdisk 'ci_local\bi_boot\ramdisk' --cmdline ''
  kernel   36,801,024 bytes
  ramdisk           0 bytes
  ```

**Conclusion: this is not a CI fluke. boot.img's own ramdisk genuinely has zero bytes in this firmware,**
independently reproduced with the official Google tool against a fresh download, on a different machine,
in this session. There is no `default.prop`/`prop.default` inside boot.img's own ramdisk to read, because
there is no ramdisk content there at all.

### 1.1 Why it's empty, and where the real generic ramdisk actually lives

`bundle_boot/vendor_boot_header.txt` (and the same header re-derived locally from the fresh download,
`ci_local/vendor_boot_header_local.txt`) names the two vendor-ramdisk fragments packed inside
`vendor_boot.img`:

```
--ramdisk_type 1 --ramdisk_name ''          --vendor_ramdisk_fragment bi_vendor_boot/vendor_ramdisk00
--ramdisk_type 1 --ramdisk_name 'init_boot' --vendor_ramdisk_fragment bi_vendor_boot/vendor_ramdisk01
```

Fragment 01 is explicitly **named `init_boot`** by this device's own build. On header-version-4 GKI
devices Google's `init_boot.img` partition is normally where the generic ramdisk (the one carrying
`/init`, `/debug_ramdisk`, `/system/etc/ramdisk/build.prop`, etc.) lives, separate from `vendor_boot.img`.
This device does not ship a physical `init_boot` partition at all (it is not in the owner's AP-part list —
decision #5 in `analysis/DECISIONS.md` — and was not found as a separate image inside the firmware tgz).
Xiaomi's build has folded that same generic-ramdisk content into `vendor_boot.img` itself, as a *second*
vendor-ramdisk fragment that merely happens to be named the way the partition it's standing in for would
be named. That is consistent with (not contradicted by) `boot.img`'s own ramdisk being empty: there is
simply nothing else left to put there once the generic ramdisk moved into `vendor_boot.img`.

**Unpacked fragment 01 locally and confirmed this directly** (decompression/extraction detail in §3 below)
— its file tree is exactly the stock AOSP generic/init-boot ramdisk layout: `/init`, `/dev`, `/proc`,
`/sys`, `/mnt`, `/metadata`, `/second_stage_resources`, `/debug_ramdisk` (empty directory, present as a
mount point only), `/system/bin/snapuserd`, `/system/bin/snapuserd_ramdisk`,
`/system/etc/init/snapuserd.rc`, `/system/etc/ramdisk/build.prop`. **No `default.prop`, no
`prop.default`, no `/force_debuggable`, no `/adb_debug.prop` anywhere in this fragment** — the debug-ramdisk
mechanism described in §2 exists as a mount point but is completely inert in the stock firmware.
`/system/etc/ramdisk/build.prop` itself (already extracted by the earlier CI run, re-confirmed here)
carries only `ro.product.bootimage.*` / `ro.bootimage.build.*` partition-fingerprint properties — it is
not the file the task was looking for.

### 1.2 Where ro.secure / ro.debuggable / ro.adb.secure actually live today

They are **not** in any boot-chain ramdisk at all. Found directly in the already-extracted EROFS tree,
`bundle/tree/system/system/build.prop`:

```
bundle/tree/system/system/build.prop:229:ro.secure=1
bundle/tree/system/system/build.prop:231:ro.adb.secure=1
bundle/tree/system/system/build.prop:233:ro.debuggable=0
```

(Same trio, same values, also present in `vendor/build.prop:91` for `ro.adb.secure=1`, and mirrored
byte-for-byte in the CN `OS1` bundle at `cmp_os1/bundle_os1/tree/system/system/build.prop:234-238` — this
is an unremarkable stock "user" build configuration, not something Xiaomi customized.) This matches modern
system-as-root Android: these three properties are compiled into the **system partition's** build.prop by
the build system (`PRODUCT_DEFAULT_PROPERTY_OVERRIDES`), not into a ramdisk `default.prop` file the way
pre-Android-10 devices did it. `system`'s own SELinux `plat_property_contexts`
(`bundle/tree/system/system/etc/selinux/plat_property_contexts:1147,1176,1177`) labels `ro.debuggable` and
`ro.secure` as `userdebug_or_eng_prop` (exact bool/int) and `ro.adb.secure` as `build_prop` (exact bool) —
i.e. these are `ro.*` (set-once, by `init`, at property-service load time) properties that cannot be
`setprop`'d at runtime by an ordinary process; only the mechanism in §2 (which writes them by feeding
`init`'s property loader an extra `.prop` file at boot) can change their effective value without actually
rewriting `system/build.prop` inside the system image.

**Why this matters for the repack plan:** `ci/repack_job.sh`'s `TOUCHED_PARTS` is currently
`"product system_ext mi_ext vendor"` — `system` is explicitly **not** touched, and the design doc it
points at scopes the whole repack to those four EROFS partitions plus (as of 2026-12-25) one vendor file
edit. Directly editing `system/build.prop`'s `ro.debuggable=0`→`1` would mean (a) adding `system` to
`TOUCHED_PARTS`, a real scope expansion the owner has not asked for, and (b) invalidating `system`'s AVB
hash descriptor, which the project's current AVB plan (vbmeta flags=3, see §4) does cover but which is a
strictly bigger, harder-to-reverse change than touching `vendor_boot.img` alone. This is the first concrete
reason the officially-sanctioned debug-ramdisk mechanism (§2) is the better fit here, independent of it
also being "the AOSP way": it requires touching **zero** bytes of `system`, and confines the whole
debug/release difference to one already-AP-part image, `vendor_boot.img`.

## 2. The debug-ramdisk / adb_debug.prop mechanism: read straight from AOSP source, not summarized secondhand

Fetched and read directly in this session (not taken from a blog or Stack Overflow writeup):
- `https://source.android.com/docs/core/tests/vts/vts-on-gsi` (official doc, "VTS testing with debug
  ramdisk")
- `system/core/init/first_stage_init.cpp` (`android.googlesource.com`, `refs/heads/main`)
- `system/core/init/init.cpp` (same repo/branch)
- `system/core/rootdir/adb_debug.prop` (`android-15.0.0_r1` tag, the canonical file content)

### 2.1 What it's for, per Google's own doc

Since Android 10, the user-build GSI used for VTS/CTS-on-GSI compliance testing is release-signed (`user`
build type) and can't do `adb root`. Google's fix: ship an *additional*, separate boot image
(`boot-debug.img`, or for GKI devices with a `vendor_boot` partition, `vendor_boot-debug.img`) that is
**not release-signed**, can only take effect when **the device is unlocked**, and when flashed instead of
the stock boot/vendor_boot image, loads an extra property file (`adb_debug.prop`) and a userdebug SELinux
policy that together allow `adb root` on an otherwise-`user`-build system image — without ever touching
`system.img` itself. The doc explicitly frames `vendor_boot-debug.img` vs `vendor_boot.img` as two
side-by-side, independently flashable artifacts for exactly GKI devices like this one. This is precedent,
not inspiration: it means the "two distinguishable build outputs" requirement in §4 below is literally how
Google already ships this feature for its own compliance-testing use case.

### 2.2 Exact code path (quoted from source read in this session)

**First-stage init** (`first_stage_init.cpp`, `FirstStageMain()`):
- Unconditionally, on every boot, mounts a tmpfs at `/debug_ramdisk` (`mode=0755,uid=0,gid=0`) — this is
  the directory this project found already present (but empty) in `vendor_ramdisk01`; it exists purely as
  a mount point, not as ramdisk content.
- Then:
  ```cpp
  // If "/force_debuggable" is present, the second-stage init will use a userdebug
  // sepolicy and load adb_debug.prop to allow adb root, if the device is unlocked.
  if (access("/force_debuggable", F_OK) == 0) {
      // copies /adb_debug.prop                    -> kDebugRamdiskProp      (under /debug_ramdisk)
      // copies /userdebug_plat_sepolicy.cil        -> kDebugRamdiskSEPolicy (under /debug_ramdisk)
      setenv("INIT_FORCE_DEBUGGABLE", "true", 1);   // signal for second-stage init
  }
  ```
  Both source files (`/force_debuggable`, `/adb_debug.prop`, and optionally
  `/userdebug_plat_sepolicy.cil`) are read from the **root of the ramdisk that became `/` after first-stage
  switch-root** — i.e. for this device, the combined tree assembled from `vendor_ramdisk00` +
  `vendor_ramdisk01` (boot.img's own ramdisk contributes nothing, per §1). The copy step is best-effort
  (`LOG(WARNING)`, not fatal) if either source file is missing.

**Second-stage init** (`init.cpp`, `SecondStageMain()`):
  ```cpp
  const char* force_debuggable_env = getenv("INIT_FORCE_DEBUGGABLE");
  bool load_debug_prop = false;
  if (force_debuggable_env && AvbHandle::IsDeviceUnlocked()) {
      load_debug_prop = "true"s == force_debuggable_env;
  }
  unsetenv("INIT_FORCE_DEBUGGABLE");
  if (!load_debug_prop) { UmountDebugRamdisk(); }
  PropertyInit();                 // loads /debug_ramdisk/*.prop with highest priority if still mounted
  UmountSecondStageRes();
  if (load_debug_prop) { UmountDebugRamdisk(); }
  ```
  The unlocked check is **`AvbHandle::IsDeviceUnlocked()`**, AVB's own notion of device-unlocked state
  (the same `ro.boot.verifiedbootstate=orange` signal this repo's own
  `system_ext/etc/init.secureboot.rc` already keys off of to set `ro.secureboot.lockstate=unlocked` — see
  `bundle\tree\system_ext\etc\init.secureboot.rc:5-6`). **This device is already confirmed unlocked**
  (multiple independent confirmations already in `analysis/DECISIONS.md`, e.g. line 438: "confirmed already
  a non-issue on this unlocked unit"), so this gate is not a new risk to evaluate — it is already satisfied
  by the state the project is already operating in.

**Canonical `adb_debug.prop` content** (fetched verbatim from `android-15.0.0_r1`):
```
# Note: This file will be loaded with highest priority to override
# other system properties, if a special ramdisk with "/force_debuggable"
# is used and the device is unlocked.

# Disable adb authentication to allow test automation on user build GSI
ro.adb.secure=0

# Allow 'adb root' on user build GSI
ro.debuggable=1

# Introduce this property to indicate that init has loaded adb_debug.prop
ro.force.debuggable=1
```
`ro.adb.secure=0` is exactly "no RSA-key confirmation dialog on the phone" (that dialog is `adbd`'s
authentication step, gated by this property) — i.e. this is precisely the "免授权 adb" the owner asked
for, using Google's own stock file content, unmodified.

### 2.3 Design conclusion for this device

Two files need to be added, at the **root** of the combined vendor-boot ramdisk tree (concretely: inside
`vendor_ramdisk01`, since that is already the fragment carrying `/init` and the `/debug_ramdisk` mount
point — putting them in the other fragment would work identically since both get combined into one root
tree, but co-locating them with the fragment that already owns `/debug_ramdisk` keeps the diff smaller and
easier to audit):
- `/force_debuggable` — empty, 0-byte, root-owned regular file.
- `/adb_debug.prop` — exactly the three-line stock AOSP content quoted above.

`boot.img` itself needs **zero** changes (its ramdisk is empty either way — see §1). `system/build.prop`
needs **zero** changes (the override happens entirely at property-load time via the debug ramdisk, per
§2.2). This is the minimal-diff, AOSP-sanctioned route, and it is the one this report recommends.

`userdebug_plat_sepolicy.cil` is the one piece of Google's mechanism **not** included in this plan, and is
an explicit open item, not a silent omission: this project has no extracted Xiaomi-specific userdebug
sepolicy for this exact build, and generating a correct one would need the AOSP sepolicy build tooling for
this device, which is out of scope for a static-analysis repo like this one. Recommendation: ship the
debug variant **without** it first (just `/force_debuggable` + `/adb_debug.prop`) — this alone flips
`ro.debuggable`/`ro.adb.secure`/`ro.force.debuggable` and should be enough for plain `adb` connect +
`adb root` for log/bugreport-level debugging. If real-device testing shows SELinux denials blocking some
specific diagnostic action that needs the userdebug policy overlay, add the `.cil` file as a follow-up
once one can be sourced or built for this device — don't block the whole feature on it up front.

## 3. Vendor-boot ramdisk fragments: unpacked and inspected locally, tooling built from scratch on this machine

No `lz4`, `cpio`, `tar`, or C compiler (no Visual C++ Build Tools — `pip install lz4` failed for exactly
that reason) exists on this machine outside of Python itself. Rather than stopping at "the right tool isn't
installed", two small pure-Python scripts were written and used (both saved under `ci_local/` in the
repo's working tree for this session, not yet promoted into `ci/`):
- `ci_local/lz4legacy.py` — decodes the legacy LZ4 frame format (magic `0x184C2102`, the format
  `ci/boot_only.sh`'s own `case "$(file -b "$rdabs")" in *LZ4*) ...` branch already assumes Android boot
  ramdisks use). Verified both `vendor_ramdisk00` and `vendor_ramdisk01` start with that exact magic before
  trusting the decoder on them.
- `ci_local/cpio_extract2.py` — parses the `070701` "newc" cpio format `unpack_bootimg.py`/AOSP ramdisks
  use. **Caught and fixed one real bug in its first draft**: the `namesize` field offset inside the 110-byte
  newc header is 88, not 94 (miscounted on the first attempt, which produced a garbage huge "size" and
  walked off the end of the buffer) — the corrected, working version's output is the fragment-01 listing
  already quoted in §1.1.

This is offered as evidence the unpack was actually re-derived from the raw bytes on this device in this
session, not just re-stated from the earlier CI run's already-interpreted output — the earlier CI run used
the real `lz4`/`cpio` Linux binaries in GitHub Actions; this session independently re-implemented the same
two decoders to get the same answer on a machine that has neither binary.

`vendor_ramdisk00` (the other fragment, `ramdisk_name=''`) was downloaded and LZ4-decompressed but not
re-parsed with the cpio extractor in this session — its file list was already fully captured by the
earlier CI run (`bundle_boot/vendor_boot_vendor_ramdisk00_ls.txt`: `first_stage_ramdisk/fstab.*`,
`lib/modules/*.ko`, standard vendor-side kernel-module tree) and nothing in this session's findings
contradicts that inventory, so re-parsing it added no new information.

## 4. Two build variants, cleanly: design for `ci/repack_job.sh`

**The owner's hard requirement** — release must be unable to "accidentally still have" the debug channel
— rules out any design where a human has to remember to flip a flag back before a release build. The
design below instead makes the pipeline **always produce both outputs in one run**, under two fixed,
self-documenting paths, with an automated equality check between them everywhere except the one file that
is supposed to differ.

### 4.1 Why `vendor_boot.img` is the *only* file that needs to differ

Per §1-§3: every other AP-part image — `boot.img`, `dtbo.img`, `vbmeta.img`, `vbmeta_system.img`,
`recovery.img`, and the four `super.img`-packed EROFS partitions `ci/repack_job.sh` already touches
(`product`/`system_ext`/`mi_ext`/`vendor`) — has **no relationship at all** to the debug-adb mechanism.
`boot.img`'s ramdisk is empty either way; `system` (where the static `ro.secure`/`ro.debuggable` trio
lives) is out of scope and untouched by this feature either way. The entire feature is "does
`vendor_boot.img`'s ramdisk fragment carry `/force_debuggable` + `/adb_debug.prop` or not" — a one-file
difference, matching Google's own `vendor_boot.img` vs `vendor_boot-debug.img` precedent from §2.1 almost
exactly.

### 4.2 Concrete plan for the script

This is additive to the existing scaffold, not a rewrite of it; `ci/repack_job.sh` does not currently touch
`boot`/`vendor_boot`/`dtbo`/`vbmeta*`/`recovery` at all (it is scoped to the four EROFS partitions plus the
one vendor `.rc` edit), so none of this conflicts with what's already there — it is a new step appended
after the existing ones, emitting its own pair of output files.

1. Reuse the existing `boot_only.sh`-style fetch (firmware tgz → `images/vendor_boot.img`) and the same
   official `unpack_bootimg.py` to unpack it, recovering the exact `mkbootimg` args from
   `vendor_boot_header.txt` (this project already captures this file; reuse it as the repack recipe rather
   than re-deriving header fields by hand).
2. Unpack both vendor-ramdisk fragments (LZ4-legacy decode → cpio extract; §3's scripts, promoted from
   `ci_local/` into `ci/` and hardened, or the Linux `lz4`/`cpio` binaries `boot_only.sh` already relies on
   — CI has them, so there is no strict need to keep the pure-Python fallback outside of this
   no-toolchain Windows session).
3. Produce **two** trees from the *same* unpacked fragment 01:
   - `release/` tree: byte-identical to stock (no new files).
   - `debug/` tree: stock tree **plus** `/force_debuggable` (0 bytes) and `/adb_debug.prop` (the 3-line
     stock content from §2.2), both root-owned, mode matching other root files in the same fragment.
4. Re-pack each tree back to cpio (`newc`) + legacy-LZ4, then reassemble `vendor_boot.img` for each
   variant via `mkbootimg.py` using the args recovered in step 1, producing:
   - `repack_out/release/vendor_boot.img`
   - `repack_out/debug/vendor_boot-debug.img` (naming deliberately mirrors Google's own
     `vendor_boot-debug.img` convention from §2.1, so the filename itself states what it is without
     needing a separate flag to remember)
5. Copy (not regenerate) every other AP-part image (`boot.img`, `dtbo.img`, `vbmeta*.img`, `recovery.img`,
   and the already-rebuilt EROFS `product`/`system_ext`/`mi_ext`/`vendor` images) into **both**
   `repack_out/release/` and `repack_out/debug/` from the one set this script already builds — never built
   twice, just hard-linked or copied into both output directories.
6. **Automated guard, not a manual promise:** at the end of the run, `sha256sum` every file in
   `repack_out/release/` and `repack_out/debug/` except `vendor_boot*.img`, and `exit 1` loudly if any pair
   doesn't match. This is the mechanical enforcement of "the release build cannot accidentally carry the
   debug channel, or anything else different" — a future edit to this script that accidentally lets some
   other file diverge between the two trees fails the build instead of shipping silently.
7. A one-line `repack_out/VARIANTS.txt` manifest naming exactly which file differs (`vendor_boot.img` /
   `vendor_boot-debug.img`) and what the difference is (two named files added to one ramdisk fragment),
   so a human flashing either output later has the answer without re-deriving it from the script.

No `--variant=` flag, no environment switch, nothing to set and forget: the script's single invocation
always yields both labelled outputs side by side.

### 4.3 AVB / signing: leans on this project's own already-planned vbmeta change, adds nothing new

`ci/repack_job.sh`'s own existing (not-yet-run) step 7 template already plans to regenerate
`vbmeta.img`/`vbmeta_system.img` with `--flags 3` (hashtree-disabled **and** verification-disabled
combined) — a decision already driven by the EROFS partitions this script rebuilds, independent of this
feature. AVB verification-disabled at the top-level `vbmeta` means no partition's hash descriptor is
checked at all, `vendor_boot` included — so `vendor_boot-debug.img`'s footer does not need to be
re-signed against a real device key; a throwaway/test-key AVB footer (or even an unsigned one, matching
what `vbmeta flags=3` already tolerates project-wide) is enough, consistent with Google's own doc in §2.1
explicitly noting that a debug ramdisk's non-release-signed image is fine specifically *because* it can
only take effect on an unlocked device. **This device is independently already confirmed unlocked**
(§2.2), so the AVB gate that matters for this feature (`AvbHandle::IsDeviceUnlocked()`) would pass even if
the project's own `vbmeta flags=3` step were for some reason not yet in place by the time this ships —
two independent reasons it should work, not one fragile one.

## 5. What is confirmed vs. what genuinely still needs a real device

**Confirmed in this session, with direct evidence (re-derived from raw bytes, or read straight from AOSP
source, not assumed):**
- `boot.img`'s own ramdisk is genuinely empty (re-unpacked locally with the official tool against a fresh
  download; not a CI artifact).
- The actual generic/init-boot ramdisk for this device lives inside `vendor_boot.img`'s second fragment
  (`ramdisk_name='init_boot'`), and its contents were read directly (own pure-Python LZ4+cpio decoders,
  bug found and fixed mid-session).
- `ro.secure=1` / `ro.debuggable=0` / `ro.adb.secure=1` are the current stock values, and live in
  `system/build.prop`, not in any boot-chain ramdisk.
- The exact AOSP code path that makes `/force_debuggable` + `/adb_debug.prop` work, read directly from
  `first_stage_init.cpp` and `init.cpp` on the `main` branch, plus the canonical file content from the
  `android-15.0.0_r1` tag.
- The device is already unlocked (pre-existing project finding, re-used here, not re-derived).
- `vbmeta flags=3` (verification disabled) is already this project's own planned direction for unrelated
  reasons, and independently covers this feature's AVB needs.

**Explicitly NOT verified, stated plainly rather than implied:**
- No patched `vendor_boot-debug.img` was actually built end-to-end in this session (cpio repack + LZ4
  legacy **compression** — only decompression was implemented — + `mkbootimg.py` reassembly + AVB footer).
  The plan in §4 is a design, not a tested pipeline.
- Nothing was flashed. Whether `adb` actually connects without the USB-debugging confirmation dialog after
  this change, and whether `adb root` actually succeeds, has **not** been observed on real hardware — it
  is the documented, source-grounded AOSP behavior, but this device's firmware could in principle carry an
  OEM customization to `adbd` or `init` that alters it (no such customization was found in anything
  decompiled or extracted so far, but this session did not specifically hunt for one in `adbd`'s own APEX
  or any Xiaomi init `.rc` that might intercept `ro.adb.secure`/`ro.debuggable` changes — a targeted grep
  for that would be a cheap next step before a real flash attempt).
- Whether omitting `userdebug_plat_sepolicy.cil` (§2.3) is actually sufficient for the debugging the owner
  wants, or whether some specific action will hit an SELinux denial without it, is unverified and can only
  be settled by trying it on the real device.
- The two-variant script in §4 is additive to a scaffold (`ci/repack_job.sh`) that has itself never been
  run for real even without this feature (its own header comment says so) — this design necessarily
  inherits that scaffold's own not-yet-exercised status for everything upstream of the one new step it
  adds.

As with every other finding already on record in `analysis/DECISIONS.md` for this project: the only fully
dispositive test is a real device boot.
