# "Unsupported software" Setup Wizard block screen — origin, trigger condition, AVB interaction

Status: **investigation + documentation only. No patch/manifest/conf file touched.**

Screenshot text supplied by the owner (used as the primary search target, verbatim):
- Title: `Unsupported software`
- Body: `This software version isn't supported by your device. Using it may pose security risks. Contact your sales agent for details.`

This appears **after Android has fully booted**, inside the post-boot Setup Wizard flow — confirming up front
that it is an APK/framework-level dialog, not AVB's own native/bootloader warning UI.

## 1. Package identified

The device's first-boot provisioning package is `com.android.provision` (`system_ext/priv-app/Provision/Provision.apk`,
`android:sharedUserId="android.uid.system"`, `versionName="16"`), confirmed from `analysis/apks_list.txt:10`,
`apks_out/meta/Provision.manifest_head.txt`, and `bundle/manifests/system_ext/priv-app/Provision/Provision.apk.txt`.
`out/build/com.android.provision.apk` (the file already on disk, ~20MB) targets this same package.

**Verified claim correction:** `out/build/com.android.provision.apk` is **NOT** an unmodified/original extraction.
Its SHA-256 (`033ea690...`) differs from the original pulled APK at
`apks_out/apk/system_ext/priv-app/Provision/Provision.apk` (SHA-256 `ee981540...`). `out/build/build_report.json`
confirms it is the output of a prior (2026-12-22) patch round: 4 dex patches from `analysis/patches/com.android.provision.json`
(`RequestUtils.prepareAndStartRecommendedRequest`, `.prepareAndStartPreinstallRequest`, `.startDTCarrierChannelRequest`,
`CloudConfigRequest.cloudConfigRequest`, all stubbed to `return-void` — unrelated network/cloud-config suppression,
nothing to do with this screen). `entries_changed: ["classes.dex"]` only — **resources.arsc is untouched** by that
patch. `entries_only_in_orig` lists `META-INF/CERT.RSA/CERT.SF/MANIFEST.MF` and `entries_only_in_new` is empty: this
artifact is the **pre-sign** intermediate (patched, not yet re-signed), which is also why it has no `.apk.idsig`
sibling unlike the other finished packages in `out/build/`.

A second package drives the actual first-boot flow on this **International** build:
`com.google.android.setupwizard` (`/system_ext/priv-app/SetupWizard/SetupWizard.apk`), confirmed present on this
firmware via `bundle/manifests/system_ext/priv-app/SetupWizard/SetupWizard.apk.txt` and `analysis/ledger_merged.csv`
rows `A4-031`/`E-002`/`J2-002`. **This package has never been pulled or decompiled in this repo** — it is not in
`apks_list.txt`/any `jadx_targets*.txt`, no `.apk` file exists on disk, and Google/GMS packages are explicitly out of
scope per `analysis/DECISIONS.md` ("Google apps: not touched"). No "VaultKeeper"/native anti-rollback-checker binary
of any name exists anywhere in this repo's extracted inventory (grepped file names, all `binstr_out/*.strings.txt`
native-binary string dumps, and all `bundle*/` manifests/filelists — zero hits).

## 2. String search (exhaustive, exact text from the screenshot)

Searched for the literal substrings `pose security risks`, `Contact your sales agent`, `isn't supported by your
device`, plus the resource-name hints `software_version_mismatch`/`software_account_mismatch`/`UnsupportedSoftware`
and the Chinese variant, across:
- A fresh **with-resources** jadx decompile of the *original* `Provision.apk` (the repo's existing `jadx_src/com.android.provision`
  was built with `--no-res` by `ci/jadx_job.sh`, so `resources/res/values/strings.xml` was empty there — re-ran jadx
  without `--no-res` specifically for this investigation: `jadx_src/com.android.provision.withres/`).
- All **80** already-decompiled package labels under `jadx_src/` (every Xiaomi/AOSP component this project has ever
  pulled — `ci/find_unsupported.py`-style scan, run to completion).
- The raw extracted firmware tree outside `jadx_src/`: `bundle/`, `bundle_boot/`, `bundle_apex/`, `assets_out/`,
  `btapex_out/`, `binstr_out/`, `certs_out/`, `imgtest_out/`, `dexlist_out/`.

**Result: the exact string exists in exactly one place in this entire repo** —
`jadx_src/com.android.provision.withres/resources/res/values/strings.xml`:
```
<string name="software_account_mismatch">Account verification</string>
<string name="software_account_mismatch_summary">Verifying account…</string>
<string name="software_version_mismatch">Unsupported software</string>
<string name="software_version_mismatch_summary">This software version isn\'t supported by your device. Using it may pose
security risks. Contact your sales agent for details.</string>
```
and the zh-rCN translation (`res/values-zh-rCN/strings.xml`):
```
<string name="software_account_mismatch">账号校验</string>
<string name="software_version_mismatch">软件版本不匹配</string>
<string name="software_version_mismatch_summary">该设备与软件版本不匹配，有不可知风险，请联系经销商解决。</string>
```
`res/values/public.xml` assigns these package-local, final resource IDs: `software_account_mismatch=0x7f100395`,
`_summary=0x7f100396`, `software_version_mismatch=0x7f100397`, `_summary=0x7f100398`, and `com/android/provision/R.java`
declares them as `public static final int` in **`com.android.provision`'s own R class** — i.e. this is confirmed to
be **Xiaomi's own Provision-owned resource**, not a GMS/Play-Integrity/SafetyNet/device-certification string: no such
string exists in any GMS component (none are decompiled in this project, by rule, and the resource's package-local
`0x7f10...` ID is Provision's own resource-table slot, not a shared/framework namespace). The only other repo-wide hit
was an unrelated log line in `com.miui.cloudservice` (`"canShowE2EE: software not supported."`) — a cloud
end-to-end-encryption capability check, not UI text, not this screen.

## 3. Backward trace: is the string reachable from any code path?

Searched every `.java` file in the full with-resources decompile of Provision.apk for all three ways Android code can
reach a string resource: the symbolic form (`R.string.software_version_mismatch` / `R.string.software_account_mismatch`),
the literal resource ID (decimal `2131755927`/`2131755925..28` or hex `0x7f100395..0x7f100398`), and the dynamic-lookup
form (`Resources.getIdentifier("software_version_mismatch", "string", ...)` — a pattern Provision *does* use elsewhere,
e.g. `Utils.queryString()`/`Utils.queryStringArray()`, so this was checked specifically, not assumed absent).

**Result: zero call sites, of any of the three forms, anywhere in the apk.** Only `com/android/provision/R.java` (and
the unrelated, auto-generated per-module `androidx.window.R` / `miuix.animation.R` resource-ID mirrors that every AAR
module's R class carries after AGP resource merging) reference these four fields. No `DefaultActivity`, no
`GlobalDefaultActivity`, no `State`/`Fragment` class, nothing in the package, ever loads this string. **The resource is
compiled into this build's `resources.arsc` but is dead code in this dex — there is no live condition to quote,
because nothing calls it.**

This is consistent with the project's own earlier flow mapping (`ledger_merged.csv` `J2-001`): on this International
build, `DefaultActivity`/`Utils.java` gate essentially the entire CN-only state machine behind
`Build.IS_INTERNATIONAL_BUILD` (70+ call sites found), and on `IS_INTERNATIONAL_BUILD` the flow hands off via
`WizardManagerHelper.getNextIntent()` to Google's own `com.google.android.setupwizard` rather than Provision finishing
the flow itself (the CN-only "finish inside Provision" path is `DefaultActivity.java` ~line 1558). The
`software_version_mismatch`/`software_account_mismatch` strings are most plausibly leftovers from a resource module
shared with the China-flavor build, whose caller class/method is not compiled into (or was stripped from) this Intl
flavor's dex — but regardless of *why*, the fact that stands is: **not reachable, in the code that is actually on
this device.**

## 4. AVB-disable interaction

Also searched Provision's full source for any read of verified-boot/AVB/rollback/region-lock-type signals:
`ro.boot.verifiedbootstate`, `avb`, `vbmeta`, `rollback`, `veritymode`, `CsCode`/`CustAid`. The only property-gated
logic found is unrelated region/carrier customization (`ro.miui.cust_variant`, `ro.miui.build.region`,
`persist.com.miui.rsa_region`, CU/CT/CM "customization" flags, ChinaMobile `buz` support helper) governing carousel /
home-drawer / SIM-carrier features — **none of it reads anything AVB-, signature-, or rollback-related, and none of
it is anywhere near the dead mismatch-string code.**

**Verdict on the AVB question, for the component actually inspected:** AVB verification state is **unrelated** — not
because disabling AVB happens to leave some gate closed, but because the check that would show this exact screen has
no live caller in Provision.apk at all, with or without AVB. This project's planned `--flags 3` vbmeta (disabling the
whole verification chain) cannot make this specific dead code path fire, and re-signing/dex-patching Provision with
the local key (the existing 4-patch spec, `entries_changed: ["classes.dex"]` only) does not touch resources.arsc or
this code path either.

## 5. Overall verdict

**(c) — partially INCONCLUSIVE at the whole-flow level, but (a)-CONFIRMED for the one component this repo can fully inspect.**

- For `com.android.provision` specifically: **CONFIRMED irrelevant.** The exact screenshot string is a dead,
  unreferenced resource in this APK (original and this project's own patched build alike); no condition exists to
  quote because no code calls it; AVB state is unrelated.
- For the **whole** first-boot flow on this International build: **INCONCLUSIVE.** Provision's own code hands off
  the real Intl OOBE flow to `com.google.android.setupwizard`, which **has never been pulled or decompiled in this
  repo** (out of scope by project rule, never queued in `apks_list.txt`/`jadx_targets*.txt`). That package — not
  Provision — is where this project's own earlier ledger (`J2-002`) already flagged the "likeliest stall location."
  It could contain its own equivalent check (including one that reads AVB/verified-boot state, which this project's
  `--flags 3` vbmeta plan *would* then interact with) — this cannot be ruled in or out from what is in this repo
  today. Separately, no native "VaultKeeper"/anti-rollback-checker binary exists anywhere in this repo's current
  extracted inventory, but that reflects "not found in what has been indexed/strings-dumped so far," not proof that
  no such native check exists anywhere in the firmware's unexamined native partitions.

**To fully resolve to (a) or (b):** pull `com.google.android.setupwizard`'s real APK from the firmware (add
`system_ext|/priv-app/SetupWizard/SetupWizard.apk|com.google.android.setupwizard` to `analysis/apks_list.txt` /
a `jadx_targets*.txt`, run the CI `mode=apks` + jadx jobs — the same path already used for every other real-APK pull
in this project) and repeat this exact string search + backward trace against its decompile. Until that is done, the
owner should **not** treat the Provision-level finding above as clearing the whole project's OOBE-stall risk — it only
clears Provision.

## 6. Update 2026-12-25 (continued again): SetupWizard.apk pulled, decompiled WITH resources, and checked

**Input file confirmed before proceeding:** `apks_out/apk/system_ext/priv-app/SetupWizard/SetupWizard.apk`,
15,824,843 bytes (matches the size stated when the file was handed off; verified again with `Get-Item`/`Get-FileHash`
immediately before decompiling — SHA-256 `c95b47ecad2ab8d565f8cd5b92193e59978984b3b0399c4cf0d8328157afa8fc`).

**Decompile:** ran the project's own jadx (`tools/jadx` 1.5.7, bundled `tools/jre17` OpenJDK 17.0.21.1, since no
system Java was on PATH on this Windows box) **without** `--no-res` — i.e. deliberately not the
`ci/jadx_job.sh` convention (which always passes `--no-res`), exactly as this project's own Provision re-check
in section 2 above had to do, and for the same reason: a `--no-res` cache would hide `resources.arsc` content.
Output: `jadx_src/com.google.android.setupwizard.withres/` (new folder; the package had no prior entry in
`jadx_src/` at all — confirmed absent before this run). Decompile completed (`exit_code 3`, i.e. jadx's own
"finished with errors" status): 9,303 classes / 49,478 methods loaded, 7,248 top-level classes processed, 40
method-level decompile errors (0.5%) in unrelated AndroidX/GMS-internal code (RecyclerView, CoordinatorLayout,
obfuscated `com.google.android.libraries.*` classes) — normal jadx behavior on a large, partially-obfuscated/
R8-shrunk Google APK, and none of the failed methods are anywhere near the classes checked below. The manifest
resolved cleanly: `package="com.google.android.setupwizard"`, `versionName="236.827749626"`, `targetSdkVersion="36"`
(Android 16/Baklava). `resources/res/values*/` is fully populated (137 locale/config-qualified `values-*` folders,
including `values-zh-rCN`/`-zh-rHK`/`-zh-rTW`) — confirming this was genuinely decompiled **with** resources,
not a repeat of the Provision false start.

**Step 1 — exact string + resource-name search, literal AND cross-package-ID:**
- Literal substrings `Unsupported software`, `pose security risks`, `Contact your sales agent`,
  `isn't supported by your device`, and the Chinese equivalents (`不支持的软件`, `软件版本不匹配`, `联系经销商`,
  `不可知风险`, `该设备与软件版本不匹配`) — searched across the **entire** decompile tree (`resources/` — all 137
  `values*` folders, `layout/`, `xml/`, `AndroidManifest.xml` — **and** `sources/` .java, in one pass):
  **zero matches, anywhere.**
- Resource names `software_version_mismatch`/`software_version_mismatch_summary` and siblings
  `software_account_mismatch[_summary]` as symbolic `R.string.*`, as literal decimal/hex IDs
  (`2131755927`/`2131755928`/`0x7f100397`/`0x7f100398`, and the `_925`/`_926`/`0x7f100395`/`0x7f100396` siblings):
  **zero matches** in any `.java` file under `sources/`, and `com/google/android/setupwizard/R.java` (this
  package's own, 8,000+-line generated R class) defines none of these field names — confirmed by direct grep of
  the R class, not just the general sweep.
- Cross-package reference check (the specific risk flagged in the task): searched for the literal string
  `com.android.provision` (and bare `android.provision`) anywhere in `sources/` — **zero matches**. Since Android
  resource IDs are package-local and a 0x7f10xxxx ID from Provision's table is meaningless inside SetupWizard's own
  resource table unless SetupWizard explicitly opens Provision's `Resources` via
  `createPackageContext("com.android.provision", ...)` (or an equivalent `Resources.getIdentifier(..., "com.android.provision")`
  dynamic lookup) — and no such call, or even a bare mention of the package name as a string constant, exists
  anywhere in the 7,248-class decompile. **The two packages do not reference each other's resources at all.**

**Step 2 — AVB / verified-boot / rollback / signature check:**
Searched all of `sources/` for `SystemProperties.get`, `ro.boot.verifiedbootstate`, `avb`, `vbmeta`, `rollback`,
`veritymode`, `GET_SIGNATURES`/`checkSignatures`/`getSigningCertificateHistory`. Results, all unrelated to this
screen:
- `SystemProperties` reads found: `persist.adb.tradeinmode` (trade-in mode receiver), `setupwizard.feature.*`
  (generic feature-flag plumbing, `goy.java`/`gwf.java`), `ro.debuggable`/`aoj.feature.debug` (debug-build gating),
  `ro.boot.hardware.sku`/`ro.boot.hardware.revision`/`ro.build.characteristics`/`ro.hardware.type` (device-model
  branching for UI, not a pass/fail gate), `ro.boot.warranty.sku` (a boolean "is this a UTM unit" check, unrelated),
  `ro.boot.cid` (`hfe.java` — carrier-ID constant used elsewhere in GMS/partner config, never read anywhere near
  a mismatch/unsupported string). **None of these feed any string-display decision; none are AVB/verified-boot/
  rollback-index properties.**
- The literal substring `rollback` appears **71 times**, all unrelated: Android `SQLite`/Room `ROLLBACK TRANSACTION`
  statements, a GMS "Early Update Rollback" feature (an *account sign-in* UI flow retry mechanism, nothing to do
  with firmware/dex rollback-index or AVB), and generic "task/activity state rollback" naming in the onboarding
  orchestrator. No hit is `android.os.SystemProperties`-based AVB state, no hit touches `vbmeta`/`avb`/
  `veritymode`/`verifiedbootstate` (those four exact tokens: **zero matches** in the whole decompile).
- `getPackageInfo`/`getSigningCertificateHistory`/signature checks found: `SilentProvisioningProvider` checks the
  **calling package's** signing certificate (an authorization gate for which app may silently request enterprise
  provisioning — the opposite direction from "check this device's own signing/verification state"), plus ~20
  ordinary `getPackageInfo(context.getPackageName(), ...)` version-code lookups (self version checks for feature
  gating, e.g. GMS/Play-services version comparisons for Play-Services-dependent UI). **None reads AVB, verified-
  boot state, or a rollback index; none determines whether to show an "unsupported software" style screen.**
- `Xiaomi`/`miui` text appears 4 times total, all inside bundled **AndroidX CameraX** device-quirk workaround
  lists (`"xiaomi".equalsIgnoreCase(Build.BRAND)` guards for known camera-hardware bugs on specific Xiaomi/Redmi
  models) — standard upstream AndroidX code shipped inside this APK, with no relation to OOBE/setup validation.

**Step 3 — does SetupWizard call out to another component for this check?**
Checked every outgoing IPC surface in the decompile: `bindService`/`bindServiceAsUser` (all targets are
SetupWizard's own internal services — `PartnerSetupService`, `ScreenOnClock`, `SetupNotificationService` — or
GMS's `DynamiteLoader`), `ContentResolver.call` (all targets are Google's own `SuwBridge`/partner-config/overlay
authorities — `getSuwSessionId`, `isGlifExpressiveEnabled`, `getSuwFaceEnabled`, etc. — none named anything
version/mismatch/unsupported-related, none targeting a Xiaomi/MIUI authority), and `AndroidManifest.xml`'s
component/intent-filter list (grepped for `provision`/`xiaomi`/`miui`/`mismatch`/`unsupported`/`sales`): every
`provision`-named component is Google's own **managed-provisioning (enterprise MDM)** subsystem —
`com.google.android.setupwizard.provision.{EnterpriseProvisioningWrapper,ShowProvisioningErrorActivity,
CheckDeviceManagementActivity,SilentProvisioningProvider}`, actions like `com.android.setupwizard.START_PROVISIONING`
— an entirely different meaning of "provision" (enterprise device-owner setup) with **zero textual or structural
relation** to Xiaomi's `com.android.provision` package name. **No `xiaomi`/`miui` manifest component exists at
all.** There is no discoverable call-out, by any IPC mechanism, from SetupWizard to Provision or to any other
vendor-specific component for this specific check.

**Verdict for SetupWizard.apk: (b) CONFIRMED ABSENT.** The exact screenshot strings do not exist anywhere in this
APK (resources or code), the Xiaomi-owned resource IDs that hold them in Provision are never referenced here by
any mechanism (symbolic, literal, or dynamic cross-package lookup), and no AVB/verified-boot/rollback-index/
signature-state read exists anywhere in this package's 7,248 decompiled classes that is anywhere near a
mismatch/unsupported-software decision. Combined with section 3's finding that Provision's own copy of this string
is dead code with zero callers, **both of the two real packages that drive this device's International first-boot
flow are now individually cleared** — Provision (dead resource, no caller) and SetupWizard (resource absent
entirely, no caller, no call-out).

**On naming a "next package":** the task asked, if absent here, to name precisely which other component
SetupWizard calls out to for this check — but step 3 found **no such call-out to name**. SetupWizard's only
outbound IPC targets are Google's own internal services/providers (listed above); none is Xiaomi/MIUI-owned, and
grepping its manifest for any Xiaomi/MIUI/mismatch/unsupported/sales term returns nothing. Inventing a target
package without that evidence would just be a guess, which the task asked not to do. The only remaining
theoretical location for an equivalent check is **outside the APK/dex layer entirely** — a native bootloader/
fastboot/EDL-level region-lock or anti-rollback check that would never appear in any jadx decompile — and section
1's own earlier, repo-wide sweep of every native-binary string dump (`binstr_out/*.strings.txt`) already found no
"VaultKeeper"-style checker binary anywhere in this project's current extracted inventory. That native-partition
possibility is unchanged by today's work (not newly ruled out, and not newly implicated either) — it was already
documented as the one gap in section 5, and remains so.

**AVB-disable interaction, specifically for SetupWizard (task's priority question):** **unrelated**, for the same
structural reason as Provision — not because AVB-disable happens to leave some gate closed, but because no gate
exists: the condition that would display this screen is not present in SetupWizard's 7,248 decompiled classes in
any form (dead string, dead resource ID, or live caller), so there is nothing for `--flags 3`'s AVB-disable, or
this project's own re-signing-with-local-key plan, to interact with. Re-signing/patching system APKs with a local
key does not add, remove, or touch any code in SetupWizard.apk (SetupWizard is a Google package this project's own
rule keeps untouched — "Google apps: not touched" — so it is not even a re-sign target), and disabling AVB's
verification chain does not change which lines of SetupWizard's or Provision's bytecode execute at first boot.

## 7. Overall verdict (supersedes section 5)

**(b) — CONFIRMED ABSENT**, now at the whole first-boot-flow level, not just for Provision alone.

- `com.android.provision`: dead resource, zero callers (sections 2–4, unchanged).
- `com.google.android.setupwizard`: resource/strings absent entirely, zero callers, zero call-out to Provision or
  any other vendor component (section 6, this update).
- AVB/verified-boot/rollback-index state: not read by either package in connection with this screen. This
  project's planned `--flags 3` vbmeta (AVB disabled) and local-key re-signing of system APKs (Provision, and
  whatever else is in scope — never SetupWizard, a Google package) are **demonstrably unrelated** to this specific
  screen, based on actual decompiled evidence in both of the only two packages that run during this device's
  International OOBE flow.
- Residual, not-newly-opened gap (unchanged from section 5): a native, pre-Android bootloader/fastboot-level
  region-lock/anti-rollback check, entirely outside any APK, cannot be ruled out by jadx decompilation by
  definition — but this project's existing native-binary string-dump sweep already found no evidence of one, and
  nothing checked today changes that. This residual risk is about cross-region flashing specifically (which this
  project does not do); it was never about same-build re-signing + AVB-disable, which is the risk this update
  resolves.

## 8. Update 2026-12-26: REAL-WORLD confirmation + the actual trigger found — `SystemServerImpl.enforceVersionPolicy()` in `miui-services.jar`

**Section 7's "(b) CONFIRMED ABSENT" verdict is SUPERSEDED. It was wrong about the screen not existing — it was only
right that Provision and SetupWizard are not the components that show it.**

**New evidence driving this update:** the owner actually flashed a stock, unmodified HyperOS3 image via fastboot
while deliberately cross-flashing regions (CN-region hardware + an International-region firmware build), and
personally witnessed this exact "Unsupported software" screen appear — after a full Android boot completed, not as
a bootloader/fastboot-level warning. This is direct, first-hand, real-device proof that the check fires somewhere
in the system. Sections 1–7's conclusion that neither Provision nor SetupWizard contains a live trigger therefore
could not mean "the screen doesn't exist" — it had to mean a third component is responsible.

**Step 1 (per this task's instructions) — cross-package resource-ID references, repeated now across every
already-decompiled package:** searched all of `jadx_src/*/sources` and `jadx_src/*/resources` (80+ packages,
includes SystemUI, Settings, SecurityCenter, MiuiDaemon, PowerKeeper, etc., every package already decompiled in
prior sessions) for the literal resource IDs `0x7f100397`/`0x7f100398` (hex and `const`-style), the decimal
equivalents `2131755927`/`2131755928`, the resource names `software_version_mismatch`/
`software_version_mismatch_summary`, and the cross-package-reference XML syntax
`@com.android.provision:string/software_version_mismatch`. **Zero matches anywhere.** This confirms the earlier
per-package findings still stand (Provision's copy really is dead, SetupWizard really doesn't contain or reference
it) — and also rules out the specific "third component reads Provision's resource ID" hypothesis from this task's
framing. The real mechanism, found below, is simpler: it does not reuse Provision's resource at all.

**Step 3 (fallback, firmware-wide, not just jadx-decompiled packages) — this is what found it.** This repo already
has a purpose-built tool for exactly this, run in a prior session and never fully mined: `ci/mmscan.py` /
`ci/mmscan_job.sh`, a byte-level scanner over **every file in the mounted firmware tree** — `classes*.dex` inside
every APK/JAR (660 zips, 1,641 dex/so members) plus every other plain file (10,685 files: native binaries, `.rc`,
`.xml`, etc.) — for a pattern list that includes `show_version_mismatch`, `software_version_mismatch`,
`software_account_mismatch`, `lock_region`, `region_lock`, and `WATU`. Its saved output, `mmscan_out/hits.tsv` /
`mmscan_out/summary.txt`, already contained the answer:

```
{'countrycode': 72, 'lock_region': 7, 'show_version_mismatch': 3, 'WATU': 3,
 'software_account_mismatch': 2, 'software_version_mismatch': 2, 'region_lock': 2}
```

Filtering out the generic/expected `countrycode` and the two already-known dead hits inside
`Provision.apk`'s `classes.dex` (software_account_mismatch / software_version_mismatch — same dead strings as
sections 2–4, now also visible in the raw dex, confirming nothing new there), the narrow, specific patterns
(`show_version_mismatch`, `WATU`, `lock_region`) hit **`system_ext/framework/miui-services.jar`'s `classes.dex`**:

```
system_ext/framework/miui-services.jar  classes.dex  WATU
  "...WATU region can't run Other build; reboot into recovery!!!..."
system_ext/framework/miui-services.jar  classes.dex  show_version_mismatch
  "...--show_version_mismatch..."
system_ext/framework/miui-services.jar  classes.dex  lock_region
  "...ro.boot.lock_region..."
```

`miui-services.jar` already has a full decompile-with-resources in this repo at `jadx_src/miui-services/sources`
(same jar analyzed in this report's unrelated `closeCloudBackup` patch work). It is a **framework jar loaded
directly into `system_server`** (not an installed APK — no `AndroidManifest.xml`, no `Activity`, no UI of its own),
running with full `android.uid.system` privilege from the earliest point of every boot.

**The exact component and condition, quoted from `jadx_src/miui-services/sources/com/android/server/SystemServerImpl.java`:**

```java
public SystemServerImpl() {
    PackageManagerServiceStub.get();
    if ("file".equals(SystemProperties.get("ro.crypto.type"))
            || "trigger_restart_framework".equals(SystemProperties.get("vold.decrypt"))) {
        enforceVersionPolicy();
    }
}

private static void enforceVersionPolicy() {
    if (isLockRegion()) {
        Slog.e(TAG, "WATU region can't run Other build; reboot into recovery!!!");
        rebootIntoRecovery();
    }
    if (!"locked".equals(SystemProperties.get("ro.secureboot.lockstate"))) {
        Slog.d(TAG, "enforceVersionPolicy: device unlocked");
        return;
    }
    if (isIndiaHardware() && isDpcDlcProduct()) {
        if (SystemProperties.get("ro.product.mod_device", "").contains("_in")) {
            Slog.d(TAG, "enforceVersionPolicy:no in device");
            return;
        } else {
            Slog.e(TAG, "IN hardware can't run Global build; reboot into recovery!!!");
            rebootIntoRecovery();
        }
    }
    if (isCnHardWare() && Build.IS_INTERNATIONAL_BUILD) {
        Slog.e(TAG, "CN hardware can't run Global build; reboot into recovery!!!");
        rebootIntoRecovery();
    }
}

private static boolean isLockRegion() {
    String str = SystemProperties.get("ro.miui.customized.region", "");
    String str2 = SystemProperties.get("ro.boot.lock_region", "");
    return (TextUtils.isEmpty(str2) || "other".equals(str2) || str.equals(str2)) ? false : true;
}

private static void rebootIntoRecovery() {
    BcbUtil.setupBcb("--show_version_mismatch\n");
    SystemProperties.set("sys.powerctl", "reboot,recovery");
}
```

`BcbUtil.setupBcb()` (`jadx_src/miui-services/sources/com/android/server/BcbUtil.java`) talks to the local
`uncrypt` socket to write a command string into the Block Control Block (the standard AOSP recovery-command
mechanism, stored on the `misc` partition) and then `SystemProperties.set("sys.powerctl", "reboot,recovery")`
immediately reboots the device into recovery mode with that BCB command pending. Recovery's own native UI then
renders the block screen — this project's own earlier native-string dump of the recovery ramdisk
(`recovery_out/hits.txt`) already shows `librecovery_ui_ext.so` contains a literal `version_mismatch` string
token, confirming recovery's UI code (not Provision, not SetupWizard, not any APK at all) is what actually paints
the title/body text for this screen. **This also resolves the apparent paradox in this task's own framing:** there
is no cross-package resource-ID reference anywhere (confirmed again in Step 1 above) because the mechanism isn't a
shared resource at all — Provision's `software_version_mismatch` string is simply unused, coincidentally similar
text that was authored once (and abandoned) in an APK resource table, while the real, live screen is native
recovery-UI content, reached via a `system_server` → BCB → reboot-to-recovery hop that crosses no APK boundary.

**Why this matches the owner's observation exactly — the "post-boot, not bootloader-level" detail:**
`SystemServerImpl`'s constructor runs during `system_server` bring-up, i.e. genuinely **after** the kernel/early
boot/Zygote stage, as the owner described ("not a bootloader/fastboot-level warning — a post-boot Android
screen"). On a mismatch it immediately writes the BCB and self-reboots into recovery, which is why the user sees:
device boots → (system_server starts and instantly detects the mismatch) → device reboots itself → recovery's
themed block screen. No fastboot/bootloader involvement at all until that automatic reboot.

**Why it fires even on an unlocked bootloader (matching the owner's real test):** the `isLockRegion()`/WATU branch
runs **unconditionally**, before the `ro.secureboot.lockstate` check. The two *other* region checks in the same
function (`isIndiaHardware()`+`isDpcDlcProduct()`, and `isCnHardWare()`+`Build.IS_INTERNATIONAL_BUILD`) are gated
behind `"locked".equals(ro.secureboot.lockstate)` and return early ("device unlocked") on an unlocked bootloader —
but the WATU/`isLockRegion()` check at the top has no such gate. This is exactly why cross-flashing worked as a
real-world trigger regardless of bootloader-unlock state.

**The condition itself — resolving this task's central question (region/CSC vs. AVB/verification):**
`isLockRegion()` reads exactly two `SystemProperties`, both plain customization/region tokens, nothing else:
- `ro.boot.lock_region` — a `ro.boot.*` property, meaning it is sourced from the bootloader/kernel cmdline at
  boot, **not from any file inside the `system`/`vendor`/`product`/`system_ext` images this project's work
  touches.** Confirmed absent from every prop/file in this repo's entire extracted firmware tree (searched with
  the same tooling used for `ro.miui.customized.region` below) — consistent with it being a per-unit,
  hardware/fuse-level region token baked into this specific physical device, independent of whichever firmware
  image is flashed onto it. This is the textbook mechanism behind Xiaomi's well-known "can't cross-flash CN↔Global"
  hard block: the physical unit's own `lock_region` never changes no matter what you fastboot-flash.
- `ro.miui.customized.region` — by contrast, this **is** a property of the flashed firmware: it is explicitly
  whitelisted in `system_ext/etc/cust_prop_white_keys_list` (confirmed present in this repo's own extracted
  `bundle/tree/system_ext/etc/cust_prop_white_keys_list:14`), i.e. a `cust`-partition-style, build-declared region
  value that changes with whatever ROM/cust package is installed.
- The condition is literally `lock_region not empty, not "other", and != customized.region` → mismatch → block.
  **A pure region/CSC-identifier comparison.** `enforceVersionPolicy()` and everything it calls
  (`isLockRegion`, `isCnHardWare`, `isDpcDlcProduct`, `isIndiaHardware`, `rebootIntoRecovery`, `BcbUtil`) contain
  **zero** reads of `avb`/`vbmeta`/`veritymode`/`verifiedbootstate`/any rollback-index property, and **zero**
  signature/certificate checks of any kind — `BcbUtil` only opens a local `uncrypt` LocalSocket to write a BCB
  command string; there is no cryptographic verification anywhere in this path. The one property that does gate
  the *other two* (non-WATU) checks, `ro.secureboot.lockstate`, is the bootloader's OEM fastboot-lock flag, not an
  AVB/vbmeta verification-state property, and it does not gate the WATU/`isLockRegion()` branch at all.
- **A second, unrelated "WATU" hit, noted so it isn't confused with the trigger above:**
  `config_need_support_lock_watu` (`RecoverySystemServiceImpl.isDeviceSupportLock()`,
  `jadx_src/miui-services/sources/com/android/server/recoverysystem/RecoverySystemServiceImpl.java`, and
  `MiuiInitServer.java`) is a HyperOS-cust-feature-flag-gated **factory-reset-lock / DPC device-management** check
  (disables factory reset when `persist.sys.dlc.lock`/`persist.sys.dpc.lock` are set) — a different feature that
  happens to share the "WATU" name fragment. It does not show this screen and does not reboot into recovery; it
  was checked and ruled out as the trigger.

**(a) vs (b) verdict for this task's core question: (a) — CONFIRMED region/CSC-only check, irrelevant to this
project's own same-region plan.**
Exact component: `com.android.server.SystemServerImpl.enforceVersionPolicy()` → `isLockRegion()`, inside
`system_ext/framework/miui-services.jar`, invoked from `SystemServerImpl`'s constructor on every normal
(file-based-encryption) boot. Exact condition: `ro.boot.lock_region` (hardware/bootloader-cmdline-sourced,
per-unit, unaffected by reflashing `system`/`vendor`/`product`/`system_ext`) not empty, not `"other"`, and not
equal to `ro.miui.customized.region` (a cust-partition property belonging to whichever firmware build is actually
flashed). This is precisely why the owner's deliberate CN-hardware + Intl-firmware cross-flash test triggered it —
the unit's fused CN `lock_region` never changed, while the freshly-flashed Intl firmware's `ro.miui.customized.region`
did not match it — and precisely why it is irrelevant to this project's actual plan: the project's plan keeps the
device on its own existing region/build (no region change, no re-flash of a different region's firmware) and only
locally re-signs/patches system APKs plus disables AVB (`--flags 3`). Neither value `isLockRegion()` reads is an
AVB/vbmeta/signature/rollback-index property, and neither value changes as a result of this project's planned
work: `ro.boot.lock_region` is outside every partition this project modifies, and `ro.miui.customized.region` stays
the same because the region/build itself is not being changed. `isLockRegion()` therefore evaluates identically
before and after this project's planned local modifications, and the two bootloader-lock-gated checks
(`isIndiaHardware`/`isCnHardWare`) remain inert on this device's already-unlocked bootloader regardless. **No part
of this screen's trigger reads AVB/verified-boot/signature/rollback state; this project's re-sign + AVB-disable
plan does not need to change to avoid it, as long as the device's region and build are not changed.**

## 9. Overall verdict (supersedes section 7)

**(a) CONFIRMED** — this is a real, live, region/CSC-only hardware-vs-firmware mismatch check, not a dead/absent
one as section 7 concluded. Found at `com.android.server.SystemServerImpl.enforceVersionPolicy()`/`isLockRegion()`
in `system_ext/framework/miui-services.jar` (a `system_server`-loaded framework jar, not an APK), which on mismatch
writes `--show_version_mismatch` to the BCB via `BcbUtil`/`uncrypt` and self-reboots into recovery, whose own
native UI (`librecovery_ui_ext.so`, confirmed to contain a `version_mismatch` string token) paints the actual
"Unsupported software" screen — explaining why the real-device test showed it as a post-boot screen that follows
an automatic reboot into recovery, and why it fired even with the bootloader unlocked (the WATU check is not
gated by `ro.secureboot.lockstate`). The check reads only two region/CSC properties
(`ro.boot.lock_region` hardware-side, `ro.miui.customized.region` firmware-side) and nothing AVB/verified-boot/
signature/rollback-related. Provision's and SetupWizard's clearances from sections 1–7 are **unaffected and still
correct** — they really don't contain or trigger this screen; the real trigger was always a third, non-APK
framework component, exactly as this task's hypothesis anticipated, though it does not work via a shared/
cross-referenced resource ID (Step 1, repeated today, still finds zero such references) — it works by an
independent native-recovery-UI screen reached through a `system_server`-triggered BCB reboot. For this project's
actual plan (same region, same build, local re-sign + AVB-disable only): **irrelevant, as long as the region/build
is not changed** — confirmed now with the real trigger identified and its condition read directly from decompiled
code, not inferred from absence.

## 10. Update 2026-12-26 (continued again): boot-phase timing traced precisely — the contradiction is SHARPENED, not resolved. Verdict: (c) INCONCLUSIVE.

Section 9's verdict was challenged on a specific, concrete ground: the owner's own real-device observation (both
the original report and their own cross-region fastboot test) was that the device **fully booted to normal Android,
reached actual Setup Wizard screens**, and the block appeared there/after — not as a visible reboot/logo-flash back
into recovery. This update traces the exact boot-phase call chain and the exact reboot mechanics to check whether
that is architecturally possible. It is not — but a second, live mechanism elsewhere was also not found, so the
contradiction with the owner's specific account remains open.

**Step 1 — exact call chain from `SystemServer.main()` down to `enforceVersionPolicy()`, quoted:**

`SystemServerImpl`'s constructor (which calls `enforceVersionPolicy()`) is not invoked by any explicit `new
SystemServerImpl()` in boot code — it runs as the side effect of a lazy static singleton. Traced the real chain,
every link quoted directly from the decompile:

1. `jadx_src/services/sources/com/android/server/SystemServerStub.java:16`:
   `private static final SystemServerStub sInstance = (SystemServerStub) MiuiStubUtil.getInstance(SystemServerStub.class);`
   — a static field, initialized the first time the JVM loads/actively uses the `SystemServerStub` class. This is
   MIUI's "stub registry" indirection pattern: the AOSP-side `SystemServerStub` class is a no-op base; MIUI's real
   implementation (`SystemServerImpl`) is registered against it via `com.miui.base.MiuiStubRegistry`/
   `ServiceManifestCollector` (`map.put("com.android.server.SystemServerStub", new SystemServerImpl.Provider())`,
   confirmed earlier in section 8) and resolved through `MiuiStubUtil.getInstance()`.
2. `jadx_src/miui-services/sources/com/android/server/SystemServerImpl.java:79-94` — the `Provider` class: `
   provideSingleton()` returns `SINGLETON.INSTANCE`, and `SINGLETON.INSTANCE = new SystemServerImpl();` is itself a
   static field of a nested class, so the real `new SystemServerImpl()` (and therefore the constructor's
   `enforceVersionPolicy()` call) fires at the exact moment `SystemServerStub`'s class initializer runs — i.e. the
   first active reference to `SystemServerStub.get()` anywhere in the process.
3. **That first reference is in `jadx_src/services/sources/com/android/server/MiuiServicesRouter.java:53-56`:**
   ```java
   public static void init() {
       collectManifests();       // registers the stub providers, incl. SystemServerStub -> SystemServerImpl.Provider
       SuperModuleStubHead.get();
       SystemServerStub.get();   // <- first live reference; triggers SystemServerImpl() construction here
       AccountManagerServiceStub.getInstance();
       ... (20+ more stub pre-warms)
   }
   ```
4. **And `MiuiServicesRouter.init()` is the literal first statement of `SystemServer.main()`**, quoted from
   `jadx_src/services/sources/com/android/server/SystemServer.java:902-908`:
   ```java
   public static void main(String[] strArr) {
       MiuiServicesRouter.init();                                  // <- enforceVersionPolicy() fires inside here
       SystemServerStub.get().markSystemRun(ZygoteInit.BOOT_START_TIME);
       BootKeeperStub.getInstance().beforeBoot();
       MiuiBpfServiceStub.getInstance().start();
       new SystemServer().run();                                   // <- startBootstrapServices()/startCoreServices()/
                                                                     //    startOtherServices() are ALL inside this call,
                                                                     //    which hasn't even started yet above
   }
   ```

**This is the earliest possible point in `system_server`'s entire userspace lifetime.** `new SystemServer()` (the
object whose `.run()` method contains every boot-phase method the task asked about) is not even constructed until
*after* `enforceVersionPolicy()` has already run. Concretely, inside `run()` itself (`SystemServer.java:947`):
`SystemServiceManager` isn't created until line 1004 (`this.mSystemServiceManager = new SystemServiceManager(...)`);
`startBootstrapServices()` isn't called until line 1044, and *inside* that method `ActivityManagerService` starts at
line 1214 (`ActivityManagerService.Lifecycle.startService(...)`) and `PackageManagerService.main()` at line 1277;
`startCoreServices()` is line 1046's sibling call, further down still. `SystemService.PHASE_ACTIVITY_MANAGER_READY`
(550) and `SystemService.PHASE_BOOT_COMPLETED` (1000) — both defined in `SystemService.java:23-24` — are boot-phase
*ordinals* fired even later than that, well inside `startOtherServices()`. **All of it is downstream of, and has no
causal path back before, the `MiuiServicesRouter.init()` call that already ran `enforceVersionPolicy()` three lines
into `main()`.** There is no Activity, no Window, no Zygote-spawned app process, no `PackageManagerService`, no
`ActivityManagerService` — nothing UI-capable of any kind — running at the point this check fires. It is therefore
**architecturally impossible**, as this code is written, for `enforceVersionPolicy()` to run after Setup Wizard (or
any other app UI) is already visible. This fully confirms the original write-up's architectural claim in section 8,
with the exact line-by-line evidence that claim lacked before.

**Step 2 — is `rebootIntoRecovery()` delayed, flagged, or conditional on anything happening first? Re-examined, quoted in full (same as section 8, re-verified line-by-line for this specific question):**
```java
private static void rebootIntoRecovery() {
    BcbUtil.setupBcb("--show_version_mismatch\n");
    SystemProperties.set("sys.powerctl", "reboot,recovery");
}
```
Two statements, no `Handler`, no `postDelayed`, no persisted flag/SharedPreferences write, no listener, no
condition on any later event. `BcbUtil.setupBcb()` → `setupOrClearBcb(true, str)`
(`jadx_src/miui-services/sources/com/android/server/BcbUtil.java:46-97`) sets `ctl.start=setup-bcb` (an init.rc
one-shot service that wires up the `uncrypt` local socket), then retries connecting to that local socket up to 30
times with a 1-second sleep between attempts (`connectService()`, lines 23-44) — a bounded wait *only* on a local
IPC handshake with a daemon this same boot already started, nothing UI-related, no dependency on Setup
Wizard/any app. As soon as that handshake succeeds (near-instant in practice, since `uncrypt` is a tiny always-on
daemon) the BCB command is written and the function returns to `enforceVersionPolicy()`, which then immediately
calls `SystemProperties.set("sys.powerctl", "reboot,recovery")` — a property `init` acts on synchronously, rebooting
the device within roughly a second. **No delay-until-later-UI mechanism exists anywhere in this path.** The "boot
into Setup Wizard first, then later reboot to recovery" shape hypothesized as a possible reconciliation in this
task's framing (a) does **not** match the real code at all.

**Step 3 — alternative/second mechanism, re-checked:** repeated the firmware-wide `ci/mmscan.py` sweep's result set
(`mmscan_out/hits.tsv`, 132 raw hit rows across all 1,641 dex/so zip members + 10,685 plain files) end-to-end for
this specific question, not just the three narrow patterns already quoted in section 8. Every `lock_region`/
`show_version_mismatch`/`WATU` hit is accounted for: `miui-framework.jar` (two unrelated `support_face_unlock_region_*`
device-feature strings — face-unlock region allow-lists, not this screen), `miui-services.jar` (the real mechanism,
unchanged), `Provision.apk` (the dead resource, unchanged), `system/bin/init` + `com.android.virt.apex` (both just
carry the literal flag string `--show_version_mismatch` because `init`'s own BCB/command-line parser needs to
recognize it when recovery re-execs with that argument — this is the **consumer** side of the same BCB mechanism
inside recovery/init, not a second, independent trigger), and a `smcinvoke_dlkm.ko` kernel-module hit on
`region_lock` that is an unrelated TrustZone/QSEE memory-region locking primitive (`smcinvoke_map_mem_region_locked`),
nothing to do with device/firmware region. **No third live location exists in this repo's firmware-wide inventory.**
Also re-confirmed `com.google.android.setupwizard`'s existing with-resources decompile (section 6) contains no
`ro.miui.customized.region`/`ro.boot.lock_region`/`lock_region` read anywhere, and no outgoing Binder/ContentProvider
call to any Xiaomi-named authority — unchanged from section 6, now cross-checked against this exact task's framing
too (a ContentProvider/Binder call *during* the wizard flow specifically). **No second mechanism was found.**

**Acknowledged gap, stated precisely rather than assumed away:** the task's framing refers to an actual screenshot of
the block screen "already in this repo's conversation history." No image file exists anywhere in this workspace for
this session to inspect (checked: no `.png`/`.jpg`/screenshot-named file under `analysis/` or elsewhere in the repo
tree). Whether the real screen the owner saw visually resembles recovery's typical themed UI or a plain
Activity-style screen **cannot be verified from this repo's files** — this is a genuine evidentiary gap, not
something the code trace above can settle either way.

**Step 4 — `ro.boot.*` property timing:** confirmed irrelevant to the bottleneck, exactly as the task anticipated.
`ro.boot.lock_region` and other `ro.boot.*` properties are populated from the bootloader/kernel command line before
`init` even starts the `zygote`/`system_server` chain, so they are already readable at the moment
`enforceVersionPolicy()` runs — which, per Step 1, is already the earliest point of `system_server`'s own lifetime.
Property availability was never the constraint; call-site timing (Step 1) is, and it points at the very start.

**Verdict: (c) — genuinely INCONCLUSIVE, but sharpened rather than left where section 9 left it.**
Two things are now certain, not inferred: (1) the one real, live mechanism found in this repo
(`SystemServerImpl.enforceVersionPolicy()`/`isLockRegion()` → `rebootIntoRecovery()`) is architecturally incapable of
producing a Setup-Wizard-hosted screen — it fires before `SystemServiceManager`, `ActivityManagerService`,
`PackageManagerService`, or `WindowManagerService` even exist, and its reboot-to-recovery is unconditional and
synchronous with no delay/flag/later-condition mechanism of any kind; (2) a repeated, now more exhaustive
firmware-wide and per-package sweep (every `mmscan.py` hit row individually accounted for, plus SetupWizard's
decompile re-checked against this task's specific IPC-during-wizard-flow hypothesis) finds **no second, independent
mechanism** anywhere in this repo's inventory that could produce a Setup-Wizard-hosted version of this screen. These
two findings together do not cancel out to a clean reconciliation — they leave the owner's specific "reached Setup
Wizard, screen appeared there/after, no visible reboot/logo-flash" account unexplained by anything in this repo's
code. The two candidate resolutions, neither provable from static analysis alone:
- **Perceptual:** the owner's boot, in reality, *did* go blank-screen → bootloader logo → recovery exactly as
  sections 8-9's mechanism predicts, but this was not consciously registered as a discrete reboot (e.g. if MIUI's
  recovery UI shares enough of the same boot-logo/splash visual treatment as normal boot that the transition looked
  continuous, or if the whole cycle was fast enough to read as "it just kept going"). Plausible, not verifiable here.
- **A genuinely separate mechanism**, most likely entirely outside what jadx can show — e.g. inside
  SetupWizard/GMS's own dynamically-loaded/R8-shrunk modules (jadx already reported 40 method-level decompile
  errors in `com.google.android.setupwizard`'s AndroxX/GMS-internal code, an acknowledged partial-coverage gap from
  section 6) or a native, pre-Android bootloader/EDL-level check (the same residual gap flagged since section 5,
  still neither newly ruled in nor out). Also plausible, also not verifiable here.

**What would resolve this definitively:** real-device evidence from the actual cross-flash event, none of which
exists in this repo today: (a) `getprop ro.boot.bootreason` read at the moment the block screen is showing — the
coded path predicts `reboot,recovery`; a different value would prove this mechanism did *not* fire and something
else did; (b) the BCB/misc-partition content itself (`--show_version_mismatch` if this path fired, something else or
empty if it didn't); (c) a full `logcat -b all` (or serial/UART capture, since `adb` may not be available yet at that
boot stage) spanning from Zygote start through the block screen, which would show (or conspicuously not show) the
exact `Slog.e(TAG, "WATU region can't run Other build; reboot into recovery!!!")` line and whether a PID/boot-count
discontinuity (i.e. an actual reboot) occurs between the "reached Setup Wizard" moment and the block screen; (d) a
screen recording of the real boot, to settle the "was there a visible logo-flash the owner didn't register" question
directly. Until one of these exists, this repo's own code evidence — now traced to the exact call site and line
number rather than inferred — says the found mechanism cannot be the whole explanation for the owner's specific
account, without being able to say what the rest of the explanation is.

## 11. Update 2026-12-26 (continued again): wider sweep — GMS package presence, SetupWizard's Dynamite usage traced concretely, Provision's full component inventory, and a broadened `action_list.json` keyword pass. Verdict unchanged: (c) INCONCLUSIVE, but the "third component" hypothesis is now substantively closed out rather than just re-asserted.

Section 10 left the owner's "continuous, no visible reboot" account unreconciled with the one real mechanism this
repo has found. This update was scoped specifically to widen the search past what sections 1–10 already checked —
GMS/Play-Services package presence, SetupWizard's Dynamite-loader usage (traced concretely, not just noted),
Provision's full activity/service/provider list (not just a targeted string search), and a broader
`action_list.json` keyword pass. The re-ruled-out `SystemServerImpl.enforceVersionPolicy()`/`isLockRegion()`
mechanism from sections 8–10 was **not** re-investigated here, per this task's own instruction.

**Step 1 — is any GMS/Play Services package already pulled or decompiled in this repo?**
Searched `analysis/action_list.json` (268 entries) for `pkg` values containing `gms`/`google`/`play`/`phonesky`, and
cross-checked `analysis/ledger_merged.csv`/`analysis/net_apps.csv`/`analysis/PLAN_SIGNING.csv` (the broader,
not-owner-decision-scoped inventories). **The real GMS core apps exist on this firmware and are tracked in this
repo's data, but none of them are pulled or decompiled:**
```
A3-045  com.google.android.gms.supervision        /priv-app/FamilyLinkParentalControls/FamilyLinkParentalControls.apk
A3-046  com.google.android.gms                     /priv-app/GmsCore/GmsCore.apk           (sharedUid com.google.uid.shared)
A3-047  com.google.android.gms.policy_sidecar_aps  /priv-app/GmsCore/m/independent/AndroidPlatformServices.apk
A3-049  com.google.android.partnersetup            /priv-app/GooglePartnerSetup/GooglePartnerSetup.apk
A3-069  com.android.vending                        /priv-app/Phonesky/Phonesky.apk
A4-033  com.google.android.gsf                     /priv-app/GoogleServicesFramework/GoogleServicesFramework.apk
```
All six are tagged `KEEP`/"GMS allowed by project" (`ledger_merged.csv`), consistent with this project's standing
rule ("Google apps: not touched"). Confirmed absent from `apks_out/apk/` (no `GmsCore`/`Phonesky`/`GooglePartnerSetup`/
`GoogleServicesFramework`/`FamilyLinkParentalControls` directory anywhere under the pulled-binary tree) and absent
from `jadx_src/` as their own decompile targets (directory listing of `jadx_src/` has no `com.google.android.gms*`,
`com.android.vending`, or `com.google.android.gsf`/`.partnersetup` folder). `action_list.json` itself doesn't even
carry these six — it only lists five GMS-*targeting* RRO resource-overlay stub packages
(`com.android.overlay.gmscontactprovider`/`.gmssettingprovider`/`.gmssettings`/`.gmstelecomm`/`.gmstelephony`),
which overlay AOSP's own stub content/settings providers, not the real GMS apps themselves.

**If this GMS hypothesis is to be checked properly, the specific package to queue next is `com.google.android.gms`
(`GmsCore.apk`, `/product/priv-app/GmsCore/GmsCore.apk`)** — the only one of the six whose own code could plausibly
implement a client-visible "device/software not supported" gate; secondary candidate `com.google.android.partnersetup`
(`GooglePartnerSetup.apk`) given its literal first-boot/OEM-partner-customization role. Add
`product|/priv-app/GmsCore/GmsCore.apk|com.google.android.gms` to `analysis/apks_list.txt` and run the CI
`apks_job.sh`+`jadx_job.sh` pair (same path used for every other real pull in this project) before concluding
anything further about a Google-originated screen.

**Reason not to expect this to actually be the answer, found before pulling it:** Google's own known
device-certification/compatibility messaging (Play Protect "device not certified", SafetyNet/Play-Integrity
attestation failures) uses Google-branded phrasing — it does not say "Contact your sales agent for details." That
exact phrase is retail/warranty-channel wording, and it is already confirmed, verbatim, to be **Xiaomi's own** dead
`software_version_mismatch_summary` string in Provision's resource table (section 2) and to match the
`version_mismatch` token already found in the native recovery UI (`librecovery_ui_ext.so`, section 8). This is
suggestive, not proof GMS is uninvolved — but it means the specific screenshot text is independently anchored to a
Xiaomi-authored string in two unrelated places (a dead APK resource and native recovery UI), which a GMS-side
mechanism would have had to coincidentally reproduce.

**Step 2 — SetupWizard's Dynamite-loader usage, traced concretely (not just flagged as present):**
`jadx_src/com.google.android.setupwizard.withres/sources/defpackage/{dli,dth,dtc,dta,dsz,dti,dtj}.java` is the
standard, shaded Play-Services-client-library "chimera"/Dynamite-loading code that any app using
`GoogleApiClient`/Play-Services-client libraries statically bundles (boilerplate, not SetupWizard-specific logic).
Traced what module it actually loads — **exactly one**, referenced by name over 20 times across these files:
`"com.google.android.gms.googlecertificates"` (`defpackage/dth.java:234`, `:297`, `:413`; `defpackage/dli.java`
throughout; `defpackage/dtc.java:14,17,20,23`), resolved via
`context.createPackageContext("com.google.android.gms", 3).getClassLoader().loadClass("com.google.android.gms.chimera.container.DynamiteLoaderImpl")`
(`dth.java:246`) against the content-provider authority `content://com.google.android.gms.chimera`
(`defpackage/drm.java:8`; `dth.java:44,297`). **This module is `GoogleCertificatesImpl`/`IGoogleCertificatesApi`** —
a signing-certificate verification helper used internally by the Play-Services client SDK to validate GMS's own
certificates when the embedding app talks to Play Services. It is not a device/firmware/region compatibility check;
no "unsupported"/"mismatch"/"compliance"/"compatibility" string or module id appears anywhere near it. The only
other live (non-shaded) GMS reference found in SetupWizard's own code is
`com/google/android/setupwizard/account/KidPostSetupWrapper.java:73`, which launches
`com.google.android.gms`(`.supervision`)`.kids.KidSet...` — Family Link parental-control setup, unrelated.

**Why a Dynamite-loaded check, if one existed, would not be visible in this static decompile at all — the
architectural point this task asked to make concrete:** `DynamiteModule.load()`'s whole design is to resolve its
*implementation* at runtime from GmsCore's own process via that `chimera` ContentProvider, and GmsCore itself can
fetch newer module code pushed from Play Store over the network without ever touching the module-loading app's own
dex. So even if some Dynamite-loadable module elsewhere in Google's ecosystem *does* implement a
compatibility/certification gate, its trigger condition would live in server-delivered module bytecode that is
never bundled into any firmware image — pulling and decompiling `GmsCore.apk` from this firmware would show, at
best, the *local fallback* version of whatever modules ship with it, not necessarily whatever a live device
actually ends up running after a Play Store sync. This is a genuine blind spot of static firmware analysis, not
something more jadx time fixes. **What hints exist in the static code about what such a module might check: none.**
The only module id referenced anywhere in SetupWizard's Dynamite-related code is `googlecertificates`; no
`deviceinfo`/`compliance`/`compatibility`/`attestation`/`integrity`-named module id string was found anywhere in
the 7,248-class decompile (re-confirmed by direct grep, not assumed from section 6's narrower pass).

**Step 3 — Provision's full activity/service/provider/receiver list (not just a targeted string search):**
Read the complete `<application>` block of `jadx_src/com.android.provision.withres/resources/AndroidManifest.xml`.
Full inventory: **28 activities** (`DefaultActivity`, `LanguagePickerActivity`, `SubScreenActivity`,
`PlaceHolderActivity`, `InputMethodActivity`, `SimCardDetectionActivity`, `MultiSimSettingsActivity`,
`OtherSettingsActivity`, `NavigationModePickerActivity`, `RecentTaskStyleActivity`, `CarouselSettingActivity`,
`LocationInformationActivity`, `CMTermsActivity`, `CongratulationActivity`, `InputMethodLicenseActivity`,
`TermsActivity`, `LocalePickerActivity`, `GoogleAccountActivity`, `FingerprintActivity`, `CUTermsActivity`,
`HomeSettingsActivity`, `BootVideoActivity`, `FontStyleActivity`, `SendUsageAndDiagnosticDataActvity`,
`KindTipActivity`, `global.CheckWifiActivity`, `global.NoPairingActivity`, `global.HavePairingActivity`,
`global.OemPostActivity`, `global.GlobalDefaultActivity`, `global.SplitAndReorganizedFlow` — 28 counting both
top-level and `global.*` groups), **3 receivers** (`TimeReceiver`, `global.EnableDataReceiver`,
`global.PartnerReceiver`), **1 provider** (`provider.ProvisionProvider`), **4 services**
(`ProvisionAnimService`, `global.ProvisionBackIconService`, `StatusBarControllerService`, `CoverScreenService`).
**None is a generic "error/block screen" activity parameterized by Intent-extra resource IDs.** Every one of the 28
activities extends `BaseActivity`, whose own abstract contract (`BaseActivity.java:49-57`) is:
```java
protected abstract Fragment getFragment();
protected abstract String getFragmentTag();
protected abstract CharSequence getListDescCharSequence();
protected abstract int getLogoDrawableId();
protected abstract int getTitleStringId();
```
— each concrete subclass hardcodes its own literal `R.string`/`R.drawable` constant for these (e.g.
`KindTipActivity.getTitleStringId()` returns the fixed `R.string.kind_tip_title`, checked directly as the closest
name match to a generic "tip/message" screen). There is no override anywhere that reads a resource ID, title, or
message out of `getIntent().getExtras()` — the pattern this task hypothesized (an external caller supplying resource
IDs to a generic block-screen activity) does not exist in this package. The one dynamic cross-package resource
lookup that does exist, `com.android.provision.utils.MinorControlUtils.getString(Context, String, String)`
(`createPackageContext(str, 0).getResources().getIdentifier(str2, "string", str)`), is called only with the literal,
hardcoded package `"com.miui.greenguard"` and resource name `"minors_mode_name"` — an unrelated minors/parental-
control feature-detection helper, not parameterized by any caller to look up a different package/resource pair.
**No indirect path to the mismatch strings exists anywhere in Provision's component surface.**

**Step 4 — broadened `action_list.json` keyword pass (certification, compliance, compatibility, deviceinfo,
attestation, keybox, sales, agent, warranty — beyond the region/cust/verify/check/lock/antirollback/device_info/
vaultkeeper terms already checked in prior sessions):** programmatically scanned all 268 entries' `pkg`/`path`/`why`
fields. Four incidental hits, all already explainable and unrelated:
- `com.miui.misound` — "compat" matched inside unrelated AppCompat/theme-calculation text in its `why` field.
- `com.miui.notes` — "agent" matched as a substring inside unrelated override-investigation prose.
- `com.miui.qr` (`/app/DeviceInfoQR/DeviceInfoQR.apk`) — "deviceinfo" matched its own package path; this is a
  device-info **QR-code display** utility for after-sales/retail counter use, confirmed no `INTERNET` permission
  (`net: ""`), no plausible path to a boot-time check.
- `com.tencent.soter.soterserver` — "attest" matched the already-documented TEE/biometric-attestation (Soter) note
  from a prior `UNSURE` recheck, unrelated to software/version compatibility.
**No new live candidate package name surfaced from this broader keyword set.**

**Overall verdict: (c) INCONCLUSIVE — unchanged from section 10's bottom line, now with this task's specific
broader-search items (GMS presence, Dynamite tracing, Provision's full component list, wider `action_list.json`
keywords) substantively checked and closed out rather than left as open hypotheses:**
- **(a) not reached.** No new live trigger was found with code evidence of its own in this update.
- **(b) reached only narrowly, for the GMS question specifically.** If the owner wants to keep pursuing a
  Google-originated-screen theory, the concrete next package to queue for a CI pull+decompile is
  `com.google.android.gms` (`GmsCore.apk`, `/product/priv-app/GmsCore/GmsCore.apk`; secondarily
  `com.google.android.partnersetup`, `GooglePartnerSetup.apk`) — named exactly, not guessed at the trigger itself.
  But this comes with an explicit caveat found while investigating, not after: SetupWizard's only concrete
  Dynamite/GMS-client usage is irrelevant (`googlecertificates` signature verification, Family Link supervision),
  the exact screenshot wording is independently anchored to a Xiaomi string found in two unrelated places already,
  and any real Dynamite-loaded compatibility check — if one exists at all — would be server-delivered module code
  that a static firmware pull may not even contain.
- **(c) remains the governing verdict for the task as a whole.** Cumulatively, across sections 1–11: Provision
  (dead resource, now also a clean full component inventory), SetupWizard (resource absent, Dynamite usage traced
  and found irrelevant), the one real live firmware mechanism (architecturally proven incapable of the
  continuous/no-reboot shape owner described), the complete firmware-wide `mmscan.py` hit set, and now GMS-package
  presence plus a materially broader `action_list.json` keyword sweep have all been checked. What would resolve
  this is unchanged from section 10: real-device evidence spanning the actual event — `logcat -b all`/serial
  capture from Zygote start through the block screen, `dumpsys activity`/`getprop ro.boot.bootreason` captured while
  the screen is showing, the BCB/misc-partition content itself, or a screen recording of the real boot — none of
  which exist in this repo today.

## 12. Update 2026-12-27: Provision's own OOBE region-selection path traced in full — a real, live region-vs-firmware mismatch signal *was* found inside Provision, but it still does not drive an `AlertDialog`; plus the explicit hardware-vs-software classification for every property in both mechanisms this report has found. Verdict: (c) INCONCLUSIVE, narrowed further.

This update was scoped to the new real-world detail that sections 8–11 did not yet account for: the owner's physical
device shows the screen **mid-OOBE, inside the live, already-booted `com.android.provision` process itself**
(confirmed separately by the owner ANR-ing and auto-restarting that exact process by rapid-tapping during the
screen), appearing right after region/locale selection in `LocalePickerFragment`. This is architecturally
incompatible with section 8–10's `SystemServerImpl.enforceVersionPolicy()` finding (which runs before
`ActivityManagerService` exists at all) — so this update does not re-open that mechanism, it hunts for a *second*,
Provision-OOBE-hosted one, exactly as asked.

### 12.1 The exact flow after locale selection, traced end to end, every link quoted

**`LocalePickerFragment.setLocale()`** (`jadx_src/com.android.provision.withres/sources/com/android/provision/fragment/LocalePickerFragment.java:302-311`):
```java
public void setLocale(String str) {
    showMiuiInitingDialog();
    PreferenceManager.getDefaultSharedPreferences(this.mActivity).edit().putString(PREF_SELECTED_LOCALE, str).apply();
    Log.v(TAG, "setLocale locale = " + str);
    Utils.recordCountryCodeOnce(str);
    if (MiuiInit.initCustEnvironment(str, this.mMiuiInitObserver)) {
        return;
    }
    Log.w(TAG, "involke initCustEnvironment failed");
}
```
`showMiuiInitingDialog()` only shows a `ProgressDialog` ("setting locale…", `R.string.setting_locale`) and only on
`mIsLiteOrLowDevice` — unrelated generic spinner, not the mismatch screen (confirmed by reading
`showMiuiInitingDialog()`/`cancelMiuiInitingDialog()` in full, lines 313-340: no mismatch string, no conditional
branch on region validity).

`MiuiInit.initCustEnvironment(str, observer)` is a real Binder call into `system_server`'s `MiuiInitServer`
(`jadx_src/miui-services/sources/com/miui/server/MiuiInitServer.java:644-661`):
```java
public boolean initCustEnvironment(String str, IMiuiInitObserver iMiuiInitObserver) throws RemoteException {
    this.mContext.enforceCallingOrSelfPermission("miui.os.permisson.INIT_MIUI_ENVIRONMENT", null);
    ...
    this.mDoing = true;
    new InitCustEnvironmentTask(str, iMiuiInitObserver).start();
    return true;
}
```
This spawns `InitCustEnvironmentTask` (a `Thread`, same file, inner class at lines 93-229), whose `run()`
(lines 196-228) calls its own private `initCustEnvironment(String str)` (lines 141-155):
```java
private boolean initCustEnvironment(String str) throws Throwable {
    CustomizeUtil.setMiuiCustVariatDir(str);
    File miuiCustVariantDir = CustomizeUtil.getMiuiCustVariantDir(true);
    File fileGeCarrierRegionPropDir = CustomizeUtil.geCarrierRegionPropDir();
    if (miuiCustVariantDir == null) {
        return false;
    }
    importCustProperties(new File(miuiCustVariantDir, MiuiInitServer.CUST_PROPERTIES_FILE_NAME), isTimeZoneAuto());
    importCustProperties(new File(fileGeCarrierRegionPropDir, MiuiInitServer.CARRIER_REGION_PROP_FILE_NAME), false);
    saveCustVariantToFile(str);
    ...
    installVanwardCustApps();
    return miuiCustVariantDir.exists();
}
```
**This is a real, live pass/fail check on the user's selected region, and its final return value is literally
`miuiCustVariantDir.exists()`** — a filesystem existence test. `CustomizeUtil.getMiuiCustVariantDir(true)`
(`jadx_src/miui-framework/sources/miui/util/CustomizeUtil.java:145-148`, the `Build.IS_GLOBAL_BUILD` branch, which
applies here since this whole flow is gated on `IS_GLOBAL_BUILD` — see 12.2):
```java
public static File getMiuiCustVariantDir(boolean z) {
    if (Build.IS_GLOBAL_BUILD && !TextUtils.isEmpty(sCustVariant)) {
        return new File(z ? getMiuiCustPropDir() : getMiuiCustDir(), sCustVariant);
    }
    ...
}
```
`getMiuiCustPropDir()` (same file, line 42/134-136) is the constant `File MIUI_CUST_PROP_DIR = new File("/system_ext/etc/cust")`.
So the check resolves to: **does `/system_ext/etc/cust/<selected-country-code>/` exist on this exact flashed
firmware?** If the user picks a region whose cust folder isn't present on this build's `system_ext` partition, this
method returns `false` all the way back up to `run()`'s `zInitCustEnvironment`, which is handed to the observer:
```java
public void run() throws Throwable {
    boolean zInitCustEnvironment = initCustEnvironment(this.mCustVarinat);
    if (this.mObs != null) {
        try { this.mObs.initDone(zInitCustEnvironment); } catch (RemoteException e) {}
    }
    ...
}
```

**This is exactly the "firmware's baked-in cust variants don't contain the selected region" signal the task asked
to hunt for, and it is real and live — but Provision's own observer callback throws the result away:**
`LocalePickerFragment`'s `mMiuiInitObserver` (lines 109-117):
```java
private IMiuiInitObserver mMiuiInitObserver = new IMiuiInitObserver.Stub() {
    public void initDone(boolean z) throws RemoteException {
        Log.v(LocalePickerFragment.TAG, "mMiuiInitObserver initDone");
        if (LocalePickerFragment.this.mDelayTask == null) {
            LocalePickerFragment.this.mDelayTask = new DelayTask();
            LocalePickerFragment.this.mDelayTask.executeOnExecutor(AsyncTask.THREAD_POOL_EXECUTOR, new Void[0]);
        }
    }
};
```
**The `z` parameter — the only place the pass/fail result of the region check reaches Provision's UI code — is never
read, logged, or branched on.** Whether `initDone(true)` or `initDone(false)` is delivered, the exact same
`DelayTask` → `DelayTask.onPostExecute()` → `LocalePickerFragment.finishSetup()` (lines 342-362) path runs
unconditionally, which does `setResult(-1)` and `this.mActivity.finish()`. **Confirmed by reading `finishSetup()` in
full: no dialog, no branch on any region-valid flag, no read of any Settings/ContentProvider value that this check
could have written.** This closes the loop the task asked about in item 1: `DefaultActivity`'s own state machine
(see 12.2) does not insert any extra region-validation screen after `LocalePickerState` either — `finishSetup()`'s
`setResult(-1)`/`finish()` is a plain Activity-result return to whatever hosts `LocalePickerActivity`, and the
`StateMachine`'s wired-in next state after `LocalePickerState` is unconditionally `ZonePickerState` (12.2), not a
conditional branch.

### 12.2 `DefaultActivity`'s state machine: no inserted validation step after locale selection

`DefaultActivity.java`'s `StateMachine.init()` wires states with `setNextState()` calls. The relevant chain,
quoted directly (`jadx_src/com.android.provision.withres/sources/com/android/provision/activities/DefaultActivity.java:1813-1858`):
```java
State stateCreate = State.create("StartupState");
State targetClass = State.create("LanguageState").setTargetClass(LanguagePickerActivity.class);
State targetClass2 = State.create("ZonePickerState").setTargetClass(ZonePickerActivity.class);
...
State targetClass14 = State.create("LocalePickerState").setTargetClass(LocalePickerActivity.class);
...
addState(stateCreate);
setNextState(stateCreate, targetClass);          // StartupState -> LanguageState
addState(targetClass);
setNextState(targetClass, targetClass14);        // LanguageState -> LocalePickerState
addState(targetClass14);
setNextState(targetClass14, targetClass2);       // LocalePickerState -> ZonePickerState
addState(targetClass2);
setNextState(targetClass2, targetClass3);        // ZonePickerState -> InputMethodState
```
**`LocalePickerState`'s wired next state is unconditionally `ZonePickerState` — there is no third, inserted state
between them that could show a validation/mismatch screen.** `LocalePickerState` itself only gates whether the
*screen is shown at all* (`isAvailable()`, lines 1510-1525):
```java
public static class LocalePickerState extends State {
    public boolean isAvailable(boolean z) {
        String[] custVariants;
        boolean z2 = Build.IS_GLOBAL_BUILD;
        if (!z2) return false;
        try { custVariants = MiuiInit.getCustVariants(); } catch (Exception unused) { custVariants = null; }
        return z2 && !MccHelper.getInstance().isTaiwanLocale() && custVariants != null && custVariants.length > 0;
    }
}
```
— a skip/show gate evaluated *before* entering the state, not a post-selection validator. **No `AlertDialog`,
`showDialog`, or any mismatch-string-bearing dialog exists anywhere in `jadx_src/com.android.provision.withres`'s
`activities/` package** (grepped directly for `AlertDialog` across the whole `activities/` folder: the only hits are
unrelated attribute/style R-class constants). Across the whole `com/android/provision` package, every live
`AlertDialog.Builder` call site was enumerated (`EnableAccessibilityController`, `CarouselSettingFragment`,
`FingerprintFragment`, `OtherSettingsFragment`, `TermsAndStatementFragment`, `TermsFragment`) — accessibility
reminders, carousel/ad-tracking cookie consent, a fingerprint warranty warning, and terms-of-service dialogs. **None
references `software_version_mismatch`/`software_account_mismatch` or displays region-mismatch text.**

### 12.3 Dynamic `getIdentifier()` hunt (task item 2) — repeated, still zero hits reaching the mismatch resource

Every `Resources.getIdentifier(` call site in the full with-resources Provision decompile was enumerated (not just
grepped for the literal resource name):
- `com/android/provision/Utils.java:1189-1205` — `queryStringArray(Context, String)` / `queryString(Context, String)`,
  the two generic dynamic-lookup helpers Provision uses elsewhere. Traced **every** call site of `Utils.queryString(`:
  all are in `OtherSettingsFragment.java:263` (`"interconnection_service_permission" + i`) and
  `ServiceStateDataHelper.java:355-429` (`getServiceNameStr`/`getServiceIntroStr`/`...+"_qcom"`/`getServiceProtectStateStr`/
  `getServiceAuthorityDeclareStr`/`getServicePermissionNameStr`/`getServiceDisagreementStr`/`getServiceSettingsStr`/
  `getServicePrivacyPolicy`, all JSON-driven "service state"/privacy-declaration string lookups parameterized by data
  from a bundled JSON config, never by a literal or variable that could resolve to `software_version_mismatch` or
  `software_account_mismatch`). **Confirmed: no call, dynamic or otherwise, ever constructs or passes the string
  `"software_version_mismatch"` or `"software_account_mismatch"` to any `getIdentifier()` call, anywhere in this
  decompile.** This repeats and reconfirms section 3's finding, now specifically against the dynamic-lookup
  hypothesis this task asked to chase, with every call site individually read rather than assumed.
- `com/android/provision/utils/MinorControlUtils.java:49` — the one **cross-package** dynamic lookup in Provision
  (`createPackageContext(str, 0).getResources().getIdentifier(str2, "string", str)`), called only with the
  hardcoded literal package `"com.miui.greenguard"` and resource name `"minors_mode_name"` (unrelated
  parental-control feature-detection). Unchanged from section 11's finding; re-confirmed here.
- `com/android/provision/fragment/InputMethodFragment.java:137` — array-type lookup for IME subtype arrays, unrelated.

### 12.4 `MiuiInitServer.deletePackagesByRegion()` and `EnableStateManager` (task item 3) — no mismatch flag, Settings key, or ContentProvider row set

`deletePackagesByRegion()` (`jadx_src/miui-services/sources/com/android/server/MiuiInitServer.java` — actually
`com/miui/server/MiuiInitServer.java:400-423`):
```java
public void deletePackagesByRegion() {
    try {
        if (!SystemProperties.getBoolean("ro.mi.os.custfeatureresolve", false)) {
            if ("IT".equals(SystemProperties.get("ro.miui.region", "")) && "eea".equals(SystemProperties.get("ro.miui.build.region", ""))) {
                packageManager.deletePackage("com.miui.fm", null, 0);
                packageManager.deletePackage("com.miui.fmservice", null, 0);
                return;
            }
            return;
        }
        List<String> stringArray = HyperOSCustFeatureResolve.getStringArray("config_delete_packages_by_region");
        ... packageManager2.deletePackage(str, null, 0) for each ...
    } catch (Exception e) { Log.e(TAG, "Exception delete package : " + e); }
}
```
This only ever **uninstalls packages** (an Italy/EEA FM-radio removal, or a cust-feature-resolve-driven deletion
list) — it has no return value consumed by anything, writes no flag, and contains no mismatch/compatibility
decision. `EnableStateManager.java` (`jadx_src/miui-services/sources/com/miui/server/EnableStateManager.java`,
read in full, 551 lines) was also grepped for `mismatch`/`unsupport`/`AlertDialog`/region-notification patterns:
zero hits relevant to this screen (the few `Unsupported*`/`AlertDialog` hits belong to unrelated input/handwriting
and xspace-user-switching classes in the same `com.miui.server` package, not `EnableStateManager` itself). **No
flag, Settings key, or ContentProvider row that Provision's later UI could read back is set anywhere in this call
chain.**

### 12.5 `CustomizeUtil`/cust-partition branch (task item 4) — confirmed to exist as a real check, but it fails silently

This is the one item where a real, live, firmware-data-driven "region not present in this build's cust partition"
check was found (12.1's `miuiCustVariantDir.exists()`). Two more code paths feed into *whether the user could even
select* an unsupported region in the first place, both read directly:
- **The on-disk source of truth**, `MiuiInitServer.getCustVariants()` (`jadx_src/miui-services/sources/com/miui/server/MiuiInitServer.java:542-560`):
  ```java
  public String[] getCustVariants() throws RemoteException {
      ArrayList arrayList = new ArrayList();
      File miuiCustPropDir = CustomizeUtil.getMiuiCustPropDir();   // "/system_ext/etc/cust"
      String[] iSOCountries = Locale.getISOCountries();
      File[] fileArrListFiles = miuiCustPropDir.listFiles();
      if (fileArrListFiles != null) {
          for (File file : fileArrListFiles) {
              if (file.isDirectory()) {
                  String name = file.getName();
                  for (String str : iSOCountries) {
                      if (str.equalsIgnoreCase(name)) arrayList.add(name);
                  }
              }
          }
      }
      return (String[]) arrayList.toArray(new String[0]);
  }
  ```
  This **literally lists the real subdirectories of `/system_ext/etc/cust/` on the flashed firmware** and is what
  populates `LocalePickerFragment`'s on-screen list by default (`LocalePickerFragment.java:128`,
  `MiuiInit.getCustVariants()`). By construction, every entry it returns already has a matching on-disk folder, so
  this source cannot itself present a region to the user that `12.1`'s `.exists()` check would then reject.
- **The override that can break that guarantee**, `LocalePickerFragment.java:130-133`:
  ```java
  String[] showDefaultRegions = MiuiCustomizeUtil.getShowDefaultRegions();
  if (showDefaultRegions != null && showDefaultRegions.length > 0) {
      custVariants = showDefaultRegions;
  }
  ```
  `MiuiCustomizeUtil.getShowDefaultRegions()` is Provision's **own** utility class (not the framework
  `miui.util.CustomizeUtil` used in 12.1 — a different class with a similar name, confirmed by package:
  `com/android/provision/MiuiCustomizeUtil.java:57-63`):
  ```java
  public static String[] getShowDefaultRegions() {
      List stringArray;
      if (IS_CUSTFEATURE_ENABLE && (stringArray = HyperOSCustFeatureResolve.getStringArray("config_show_default_regions")) != null && stringArray.size() > 0) {
          return (String[]) stringArray.toArray(new String[stringArray.size()]);
      }
      return getStringArrayRes(R.array.config_show_default_regions);
  }
  ```
  This can substitute a **different** list than the real on-disk scan — either a cust-feature-resolve-served array
  (`config_show_default_regions`, backed by `HyperOSCustFeatureResolveServer`/`CustFeatureResolveHelper`, which reads
  `cust_features.xml` from `/mi_ext/product/etc/cust_features` or `/mi_ext/product/opcust` —
  `jadx_src/miui-services/sources/com/miui/server/custfeatureresolve/CustFeatureResolveHelper.java:36-37`, confirmed
  by direct read, a firmware/`mi_ext`-partition config file, not a hardware fuse), or a **compiled APK resource
  array** (`R.array.config_show_default_regions`). **In this specific Provision.apk build, that resource array is
  empty** (`jadx_src/com.android.provision.withres/resources/res/values/arrays.xml:152-153`:
  `<array name="config_show_default_regions"></array>`), so on *this* build the override never actually fires and
  the real on-disk-scan list (`MiuiInitServer.getCustVariants()`) is what's shown — meaning, for this exact decompiled
  APK, the picker cannot currently present a region absent from `/system_ext/etc/cust/`. **But the mechanism by
  which a stale/mismatched list *could* be shown is real and present in the code**: if `config_show_default_regions`
  (cust-feature-resolve-served, or a differently-built APK's non-empty resource array) names a region whose
  `/system_ext/etc/cust/<code>/` folder is missing on a given flashed firmware (exactly the shape of a CN-hardware +
  Intl-firmware cross-flash, or any firmware/cust-partition mismatch), the user *can* select it, `12.1`'s
  `miuiCustVariantDir.exists()` check *will* then evaluate `false` for it — **and, as 12.1 showed, Provision's own
  observer callback discards that result and proceeds anyway, with no dialog.** This is a real, confirmed,
  code-level reconciliation of why this specific mechanism — even though it is live and does fire — cannot be the
  thing painting the on-screen "Unsupported software" dialog: **its only visible effect, by the code as written, is
  silent (log line `"skip, cust variant[...] is empty"` or a no-op continue — no UI).**

### 12.6 Central question, answered explicitly: hardware-fused vs. firmware/software-side, for every property in both mechanisms this report has ever found

| Property / signal | Where read | Hardware (fused, survives reflash) or Software/firmware (changes with reflash)? | Evidence |
|---|---|---|---|
| `ro.boot.lock_region` | `SystemServerImpl.isLockRegion()` (§8) | **HARDWARE.** | `ro.boot.*` prefix = sourced from bootloader/kernel cmdline, populated before `init`/`zygote` even starts (§10 Step 4). Confirmed absent from every prop/file in this repo's extracted `system`/`vendor`/`product`/`system_ext` tree (§8) — i.e. not shipped by any image this project (or a cross-flash) touches. This is the per-unit fuse/cmdline token behind Xiaomi's CN↔Global hard-lock. |
| `ro.miui.customized.region` | `SystemServerImpl.isLockRegion()` (§8) | **SOFTWARE/firmware.** | Explicitly listed in `system_ext/etc/cust_prop_white_keys_list:14` (§8) — a cust-partition-style property whitelisted for the `system_ext` partition; its value is whatever the *currently flashed* ROM/cust package declares. Changes on reflash. |
| `ro.secureboot.lockstate` | `SystemServerImpl.enforceVersionPolicy()` (§8) | **HARDWARE/bootloader-state**, with a caveat. | This is the bootloader's own OEM fastboot-lock flag (not a `ro.boot.*`-prefixed property by name, but functionally equivalent: it reflects the physical unit's `fastboot oem lock/unlock` state, which is not stored in or altered by flashing `system`/`vendor`/`product`/`system_ext` images — only by a separate bootloader-level lock/unlock command). It gates the *other two* region checks in `enforceVersionPolicy()`, not the WATU/`isLockRegion()` check. |
| `ro.product.mod_device` → `Build.IS_INTERNATIONAL_BUILD` / `Build.IS_GLOBAL_BUILD` | `LocalePickerState.isAvailable()`, `LocalePickerFragment`, `CustomizeUtil.getMiuiCustVariantDir()`, dozens of other gates (this update, §12.1-12.2) | **SOFTWARE/firmware.** | `jadx_src/miui-framework/sources/miui/os/Build.java:136-137`: `IS_INTERNATIONAL_BUILD = SystemProperties.get("ro.product.mod_device", "").contains("_global")`, `IS_GLOBAL_BUILD = ...endsWith("_global")`. `ro.product.mod_device` is an ordinary build-fingerprint-style property populated from the flashed build's own `build.prop`-equivalent, not `ro.boot.*`/cmdline-sourced. Reflashing a different build changes this value — it describes the firmware, not the unit. |
| `ro.miui.has_cust_partition` → `Build.HAS_CUST_PARTITION` | `CustomizeUtil.getMiuiCustomizedDir()`/`getMiuiCustVariantFile()` | **SOFTWARE/firmware.** | A plain `SystemProperties.getBoolean` with no `ro.boot.*` prefix; a build-layout flag set by whichever firmware image is flashed, not a hardware fuse. |
| `/system_ext/etc/cust/<country-code>/` existence (`CustomizeUtil.getMiuiCustVariantDir(true).exists()`) | `MiuiInitServer.InitCustEnvironmentTask.initCustEnvironment()` (§12.1, the real check this update found) | **SOFTWARE/firmware.** | `/system_ext` is literally one of the four partitions (`system`/`vendor`/`product`/`system_ext`) this project's own repack work reads and re-signs. The directory's contents are firmware data — they are whatever the currently-flashed image's `system_ext` partition contains, and would differ completely if a different region/variant build (or a cross-flashed firmware) were flashed onto the same physical unit. Nothing about this path is hardware-fused. |
| `/system_ext/etc/cust/` directory listing (`MiuiInitServer.getCustVariants()`) | `LocalePickerFragment.onCreate()` (§12.5) | **SOFTWARE/firmware.** | Same partition as above — a live `File.listFiles()` call against the flashed `system_ext` image. |
| `config_show_default_regions` cust-feature-resolve value | `MiuiCustomizeUtil.getShowDefaultRegions()` (Provision) → `HyperOSCustFeatureResolveServer`/`CustFeatureResolveHelper` (§12.5) | **SOFTWARE/firmware.** | `CustFeatureResolveHelper.java:36-37`: backing files are `/mi_ext/product/etc/cust_features/cust_features.xml` and `/mi_ext/product/opcust/...` — the `mi_ext`/`product` partitions, firmware-shipped feature-config data, not a hardware fuse. |
| `config_show_default_regions` compiled APK resource array (fallback) | `MiuiCustomizeUtil.getShowDefaultRegions()` (Provision), `R.array.config_show_default_regions` | **SOFTWARE** (APK-build-time, even more clearly so). | Compiled directly into `Provision.apk`'s `resources.arsc` at build time (`res/values/arrays.xml:152-153`, empty in this build) — bundled with the app, not read from hardware at all. |

**Bottom line for the central question:** across **every** region/version/compatibility-style check this entire
report has found in any session — both the already-confirmed, architecturally-incompatible-with-a-Setup-Wizard-screen
`SystemServerImpl.enforceVersionPolicy()`/`isLockRegion()` mechanism (§8-10) and this update's newly-traced, live,
Provision-OOBE-hosted `MiuiInitServer.initCustEnvironment()`/cust-directory-existence mechanism (§12.1-12.5) — there
are only **two** properties anywhere that are genuinely hardware-side and survive a reflash of `system`/`vendor`/
`product`/`system_ext`: `ro.boot.lock_region` (bootloader-cmdline-sourced, per-unit) and, with the caveat noted above,
`ro.secureboot.lockstate` (bootloader fastboot-lock state, not partition content). **Every other signal in both
mechanisms — all of §12's newly-traced chain included — is firmware/software-side**: either a `system_ext`/`mi_ext`/
`product`-partition file or directory, a build-fingerprint property sourced from the flashed build's own `build.prop`,
or a resource compiled into an APK. None of §12's chain reads anything AVB/vbmeta/verified-boot/signature/
rollback-index-related, exactly as every prior section already found for Provision and SetupWizard.

### 12.7 Verdict

**(c) — still INCONCLUSIVE on "what paints the dialog," but narrowed with new, real findings:**
- **Confirmed new finding, with exact code:** Provision's own OOBE *does* run a real, live, firmware-data-driven
  check of whether the user's selected region exists in this build's `/system_ext/etc/cust/` directory
  (`MiuiInitServer.InitCustEnvironmentTask.initCustEnvironment()`, §12.1), and this check's pass/fail result is a
  purely software/firmware-side signal (§12.6) — never hardware-fused, and never AVB/verified-boot/signature-related.
- **Confirmed new finding, with exact code:** that check's result is **discarded** by
  `LocalePickerFragment.mMiuiInitObserver.initDone(boolean z)` (§12.1) — the `z` parameter is never read — so
  Provision's own OOBE code, as decompiled, cannot be the thing painting an `AlertDialog` with the
  "Unsupported software" text after region selection: there is no branch, anywhere in the traced path
  (`setLocale()` → Binder call → `InitCustEnvironmentTask` → `initDone()` → `DelayTask` → `finishSetup()`), that
  reads this result and shows any dialog. `DefaultActivity`'s state machine also inserts no extra validation state
  between `LocalePickerState` and `ZonePickerState` (§12.2).
- **Searched and ruled out, specifically for this update:** every dynamic `getIdentifier()` call site in the full
  Provision decompile (§12.3, none reaches the mismatch resource names, by literal or variable argument);
  `MiuiInitServer.deletePackagesByRegion()` and `EnableStateManager` for any mismatch flag/Settings key/ContentProvider
  row a later screen could read (§12.4, none exists); every `AlertDialog.Builder` call site in
  `com.android.provision` (§12.2, none is this screen).
- **What remains unexplained:** the owner's specific real-device account — an `AlertDialog`-style screen appearing
  *inside* the live Provision process, right after region selection, with an ANR/auto-restart behavior proving a
  live app process — still has no corresponding code path in this repo's decompile of Provision.apk. The one live,
  software-side mismatch signal this update found and fully traced (§12.1) evaporates silently rather than
  surfacing any UI. Two possibilities, neither provable from static analysis alone: **(a)** the real device is
  running a different build of `Provision.apk` than the one in this repo's `jadx_src/com.android.provision.withres`
  (e.g. a China-flavor or different-region build where `mMiuiInitObserver.initDone()` — or a sibling class not
  present in this decompile — does branch on `z` and show a dialog using the otherwise-dead `software_version_mismatch`
  resource, which would also finally explain why that resource exists in the resource table at all); **(b)** a
  component genuinely outside this repo's current decompile set (a CN-flavor Provision build, or a class stripped
  from this Intl/Global dex but still present in resources.arsc) is responsible. **Both are named, not guessed at
  random** — they follow directly from this update's finding that the dead `software_version_mismatch` string and
  the live-but-silently-discarded region check sit right next to each other in the same package, which is
  circumstantially the strongest link found in this entire investigation, even though no call site connecting them
  was found. What would resolve this: pulling and decompiling-with-resources the **China-flavor** build of
  `Provision.apk` (if one exists in whatever source the owner's cross-flashed Intl image came bundled alongside, or
  from a separate CN retail firmware package) and repeating this exact §12.1-12.3 trace against it, specifically
  checking whether its `mMiuiInitObserver`-equivalent class reads the `initDone(boolean)` parameter.

## 13. Update 2026-12-27 (continued): HyperOS1/Android14 OS1.0.2.0 IN-variant comparison — the actual firmware flashed on the owner's test device

**Why this update exists:** every prior section (1-12) analyzed `flame_in_global_images_OS3.0.303.0.WGUINXM_20261010.0000.00_16.0_in_a8222f7a67.tgz`
(HyperOS3, Android 16, Oct 2026) — this project's own CI target, downloaded from the default `firmware_url` baked
into `.github/workflows/lab.yml`. The owner's actual physical test device was **never** flashed with that build. It
was flashed with a much older, separate firmware: `flame_in_global_images_OS1.0.2.0.UGUINXM_20241216.0000.00_14.0_in_efb97b7c6e.tgz`
(HyperOS1, Android 14, Dec 2024), present locally only as a file in `C:\Users\mujica\Pictures\flame\` — never
downloaded, unpacked, or decompiled in this repo until now. This update pulls and decompiles the two components
sections 8-12 already fully characterized for OS3 (`Provision.apk`, `system_ext/framework/miui-services.jar`) —
but from this OS1 build — and compares them directly, to test the hypothesis that OS1's *implementation* of the
region-mismatch check differs from OS3's even if the underlying *condition* (hardware `lock_region`/`hwc` fuse vs.
firmware-declared region) is the same.

### 13.1 Firmware acquisition and unpacking — same CI pipeline as every prior section, unmodified

This project's firmware-unpack pipeline (`ci/prep_mount.sh` → `ci/apks_job.sh`/`ci/jadx_job.sh`, run on
`ubuntu-latest` via `.github/workflows/lab.yml`'s `mode=apks` job) downloads its input over HTTPS with `aria2c`, so
the **local** OS1 `.tgz` file could not be fed to it directly. Rather than invent a new extraction method (and
rather than install anything new on this Windows box — no WSL distro and no 7-Zip with ext4/EROFS support are
present here, confirmed before going any other route), the original public OTA URL for this exact build was
located and verified byte-for-byte against the local file before use:
```
https://bkt-sgp-miui-ota-update-alisgp.oss-ap-southeast-1.aliyuncs.com/OS1.0.2.0.UGUINXM/flame_in_global_images_OS1.0.2.0.UGUINXM_20241216.0000.00_14.0_in_efb97b7c6e.tgz
```
`curl -sI` against that URL returned `Content-Length: 5881793361`, `ETag: "03BC8C2A25D2B857FC80A16A2B514B18-400"` —
and `os.path.getsize()` on the local file `C:\Users\mujica\Pictures\flame\flame_in_global_images_OS1.0.2.0.UGUINXM_20241216.0000.00_14.0_in_efb97b7c6e.tgz`
is **5,881,793,361 bytes**, an exact match. This is the same file, reachable by this project's existing CI
pipeline exactly as-is, so **no CI script, workflow file, or `analysis/apks_list.txt` entry was modified** — the
existing `mode=apks` job (`ci/apks_job.sh`, which already lists
`system_ext|/priv-app/Provision/Provision.apk` and `system_ext|/framework/miui-services.jar` at
`analysis/apks_list.txt:10` and `:38`) was dispatched unchanged, only with this different `firmware_url` input:
```
gh workflow run lab.yml -f mode=apks -f firmware_url="https://bkt-sgp-miui-ota-update-alisgp.oss-ap-southeast-1.aliyuncs.com/OS1.0.2.0.UGUINXM/flame_in_global_images_OS1.0.2.0.UGUINXM_20241216.0000.00_14.0_in_efb97b7c6e.tgz"
```
Run `52066339341` completed in 5m58s. `prep_mount.sh`'s `simg2img`/`lpunpack`/mount sequence worked unchanged on
this older build (`mounted mi_ext/odm/product/system/system_ext/vendor/vendor_dlkm (erofs)` — same partition
layout, same dynamic-partition/`super.img` scheme as OS3). Both target files copied successfully:
```
copied system_ext/priv-app/Provision/Provision.apk 17694960
copied system_ext/framework/miui-services.jar 7978423
```
(11 other `apks_list.txt` entries reported `MISSING` on this build — expected, since several OS3-era packages
such as `HyperPhone`, `PowerKeeper`, `AppFinder`, `MiIntentResolver` don't exist on this ~2-year-older image; this
does not affect either target file.)

**Mistake made and corrected during this update, disclosed for the record:** the artifact-fetch convenience script
`ci/fetch_art.ps1` extracts its tar into the **repository root** regardless of its `-Dest` parameter (`tar -xzf
"dl\${Name}_art\$Tar" -C .`, hard-coded to `.`, confirmed by reading the script). Running it against this OS1
artifact briefly overwrote the existing `apks_out/` working tree (itself gitignored, never committed, populated by
the OS3-firmware CI pulls every prior section depends on) with this OS1 pull's same-path files. This was caught
immediately (file sizes/timestamps checked right after), the OS1 files were copied out to `cmp_os1/apks_out_os1/`
from that temporary state before anything further happened, and `apks_out/` was then restored by re-running
`mode=apks` with the **original OS3** `firmware_url` and re-extracting that artifact over it — verified fixed by
confirming `apks_out/apk/system_ext/framework/miui-services.jar` is back to exactly **12,585,410 bytes**, matching
`analysis/BUILD_MANIFEST.md:52`'s already-recorded original size for this exact file. No file under `apks_out/`,
`jadx_src/`, `bundle/`, or any other existing project artifact was left in a modified state; this report's new
material and the OS1 extraction both live only under the new `cmp_os1/` directory, as the task required.

Final working layout for this update (all new, nothing under existing `apks_out/`/`jadx_src/`/`bundle/`/`out/`):
```
cmp_os1/
  apks_out_os1/apk/system_ext/priv-app/Provision/Provision.apk     17,694,960 bytes  sha256 0e0626c3...6d66fda1c
  apks_out_os1/apk/system_ext/framework/miui-services.jar           7,978,423 bytes  sha256 82121f02...6d3d6f287
  jadx_src/com.android.provision.os1.withres/     (jadx, WITH resources, exit=3 "finished with errors" — normal)
  jadx_src/miui-services.os1/                      (jadx, WITH resources, exit=3 "finished with errors" — normal)
  apks_job_log.txt   (full CI log of the OS1 pull)
```
Both decompiles were run **without** `--no-res` — i.e. not `ci/jadx_job.sh`'s own convention, deliberately, for the
same reason sections 2 and 6 already had to override it: a `--no-res` cache hides `resources.arsc`/`strings.xml`
content this comparison needs. `com.android.provision.os1.withres/resources/res/values/strings.xml` (96,357 bytes)
and `miui-services.os1/sources/...` both populated correctly, confirming this was a real with-resources decompile.

### 13.2 Package identity confirmed unchanged

`cmp_os1/jadx_src/com.android.provision.os1.withres/resources/AndroidManifest.xml:3-10`:
```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    android:sharedUserId="android.uid.system"
    android:versionCode="34"
    android:versionName="14"
    android:compileSdkVersion="34"
    android:compileSdkVersionCodename="14"
    package="com.android.provision"
    platformBuildVersionCode="34"
    platformBuildVersionName="14">
```
Same package name (`com.android.provision`), same `sharedUserId="android.uid.system"` as the OS3 build (section 1);
`versionName` is `"14"` here vs. `"16"` on OS3 — tracking the platform SDK level (Android 14 vs. 16), not a
meaningfully different package identity. The Chinese app label is confirmed identical too —
`cmp_os1/jadx_src/com.android.provision.os1.withres/resources/res/values-zh-rCN/strings.xml:58`:
`<string name="app_name">开机引导</string>` — exactly matching the owner's real-device OOBE screenshot/description
("开机引导" process, ANR'd and auto-restarted by rapid-tapping). The `software_version_mismatch`/
`software_account_mismatch` strings exist in this build too, byte-identical text, in both the default and
`zh-rCN` resource tables (`res/values/strings.xml:797-800`, `res/values-zh-rCN/strings.xml:698-699`:
`软件版本不匹配` / `该设备与软件版本不匹配，有不可知风险，请联系经销商解决。` — the exact owner-reported title/body). This confirms the dead
resource sections 2-4 found on OS3 was not a one-off of that specific build; it has existed, unused, since at
least this Dec-2024 build.

### 13.3 `SystemServerImpl`/`enforceVersionPolicy()` — a REAL, CONCRETE difference found: the OS3 `isLockRegion()`/WATU unconditional check **does not exist at all** in this OS1 build

This is the central finding of this update. Quoted in full,
`cmp_os1/jadx_src/miui-services.os1/sources/com/android/server/SystemServerImpl.java:94-99,223-265`:
```java
public SystemServerImpl() {
    PackageManagerServiceStub.get();
    if ("file".equals(SystemProperties.get("ro.crypto.type")) || "trigger_restart_framework".equals(SystemProperties.get("vold.decrypt"))) {
        enforceVersionPolicy();
    }
}
...
private static void rebootIntoRecovery() {
    BcbUtil.setupBcb("--show_version_mismatch\n");
    SystemProperties.set("sys.powerctl", "reboot,recovery");
}

private static boolean isGlobalHaredware() {
    String country = SystemProperties.get("ro.boot.hwc");
    if ("CN".equals(country)) {
        return false;
    }
    if (country != null && country.startsWith("CN_")) {
        return false;
    }
    return true;
}

private static void enforceVersionPolicy() {
    String country;
    String product = SystemProperties.get("ro.product.name");
    boolean isIndiaBuild = SystemProperties.get("ro.product.mod_device", "").contains("_in");
    String[] DPC_DLC_WHITE_LIST = {"air", "air_", "fire", "fire_", "gold", "gold_", "zircon", "zircon_", "chenfeng", "chenfeng_", "garnet", "garnet_", "ruan", "ruan_", "breeze", "breeze_", "beryl", "beryl_", "citrine", "citrine_", "flame", "flame_", "amethyst", "amethyst_"};
    if (!"locked".equals(SystemProperties.get("ro.secureboot.lockstate"))) {
        Slog.d(TAG, "enforceVersionPolicy: device unlocked");
        return;
    }
    for (String p : DPC_DLC_WHITE_LIST) {
        if ((p.equals(product) || (product != null && p.endsWith("_") && product.startsWith(p))) && (country = SystemProperties.get("ro.boot.hwc")) != null && (country.startsWith("India") || country.startsWith("IN"))) {
            if (!isIndiaBuild) {
                Slog.e(TAG, "IN hardware can't run Global build; reboot into recovery!!!");
                rebootIntoRecovery();
            } else {
                Slog.d(TAG, "enforceVersionPolicy:no in device");
                return;
            }
        }
    }
    if (isGlobalHaredware()) {
        Slog.d(TAG, "enforceVersionPolicy: global device");
    } else if (Build.IS_INTERNATIONAL_BUILD) {
        Slog.e(TAG, "CN hardware can't run Global build; reboot into recovery!!!");
        rebootIntoRecovery();
    }
}
```
A whole-decompile grep of `cmp_os1/jadx_src/miui-services.os1/sources/**/*.java` for `lock_region`, `isLockRegion`,
and `WATU` — the exact three identifiers that pinpointed the OS3 mechanism in section 8 — returns **zero matches,
anywhere in this build**. The method `isLockRegion()` and the `ro.boot.lock_region`/`ro.miui.customized.region`
comparison it implements on OS3 **do not exist in this OS1.0.2.0 (Android 14, Dec 2024) build's `SystemServerImpl`
at all.** This is not a different implementation of the same check — it is the complete absence of that check.
What this OS1 build has instead, inside the very same `enforceVersionPolicy()` method name, is **two older, narrower
checks** that predate the WATU mechanism:
- `isGlobalHaredware()`/`Build.IS_INTERNATIONAL_BUILD`: a CN-vs-Global hardware check, reading `ro.boot.hwc`
  (hardware-side, matching the `ro.boot.*` cmdline-sourced pattern already established as hardware-fused in §12.6)
  instead of OS3's `ro.boot.lock_region`.
- The `DPC_DLC_WHITE_LIST`/India check: a narrow, device-model-gated (`ro.product.name` against a fixed list that
  happens to include `"flame"`/`"flame_"` — this exact device) IN-hardware-vs-Global-build check, reading
  `ro.boot.hwc` for an `"India"`/`"IN"`-prefixed value.

**The decisive structural difference, and the one that resolves the real-device contradiction left open by §8-12:**
in OS3, the `isLockRegion()`/WATU branch runs **unconditionally**, before the `ro.secureboot.lockstate` gate (section
8's exact finding, re-confirmed unchanged in this repo). In this OS1 build, by contrast, **the bootloader-lock check
is the very first statement of `enforceVersionPolicy()` itself** (`SystemServerImpl.java:244-247`):
```java
if (!"locked".equals(SystemProperties.get("ro.secureboot.lockstate"))) {
    Slog.d(TAG, "enforceVersionPolicy: device unlocked");
    return;
}
```
**Every single check this OS1 build's `enforceVersionPolicy()` contains — both the India/DPC-DLC check and the
CN-vs-Global check — is gated behind this one early return. There is no unconditional branch of any kind in this
build, unlike OS3.** On an **unlocked bootloader** — which is exactly what the owner's real test device has
(stated directly in this task's own framing: "CN-region hardware, unlocked bootloader") — this function logs
`"enforceVersionPolicy: device unlocked"` and returns on its very first conditional, before reaching either the
India check or the CN/Global check, and therefore **before `rebootIntoRecovery()`/`BcbUtil`/the BCB write can be
reached by any path in this build, under any region/hardware combination.** `rebootIntoRecovery()` and `BcbUtil`
themselves are byte-for-byte the same mechanism as OS3's (`cmp_os1/jadx_src/miui-services.os1/sources/com/android/server/BcbUtil.java`,
identical `uncrypt`-socket/BCB-write/`ctl.start=setup-bcb` logic, confirmed by direct comparison against section 8's
quote) — it is only the **gating condition around the whole function** that changed.

**This directly explains the owner's real-world observation of their actual OS1 device, with code, not inference:**
a full, normal HyperOS boot animation (not recovery's), a fully-booted system with working Gboard and Google Search
already configured, and reaching Provision's OOBE screens — all consistent with `system_server` on this build
**never writing a BCB command or rebooting into recovery at all**, because `enforceVersionPolicy()` returns at its
very first line on this device's unlocked bootloader, for every one of this build's checks. The owner's
cross-flash pattern ("CN hardware + any Intl-family firmware = this block, always" vs. "Intl hardware + different
Intl sub-variants = never this block") describes the *condition* `isLockRegion()`/WATU implements on OS3 — but that
specific mechanism is architecturally incapable of firing on the actual OS1 build flashed onto this device, because
it was not written yet.

### 13.4 Provision's own OOBE region-check path (§12's `MiuiInitServer`/`LocalePickerFragment` mechanism) — confirmed UNCHANGED between OS1 and OS3, result still discarded

Repeated §12.1's exact trace against this OS1 decompile. `LocalePickerFragment.setLocale()`
(`cmp_os1/jadx_src/com.android.provision.os1.withres/sources/com/android/provision/fragment/LocalePickerFragment.java:304-313`):
```java
public void setLocale(String str) {
    showMiuiInitingDialog();
    PreferenceManager.getDefaultSharedPreferences(this.mActivity).edit().putString("pref_selected_locale", str).apply();
    Log.v("LocalPickerFragment", "setLocale locale = " + str);
    Utils.recordCountryCodeOnce(str);
    if (MiuiInit.initCustEnvironment(str, this.mMiuiInitObserver)) {
        return;
    }
    Log.w("LocalPickerFragment", "involke initCustEnvironment failed");
}
```
The observer, same file, lines 111-119:
```java
private IMiuiInitObserver mMiuiInitObserver = new IMiuiInitObserver.Stub() {
    public void initDone(boolean z) throws RemoteException {
        Log.v("LocalPickerFragment", "mMiuiInitObserver initDone");
        if (LocalePickerFragment.this.mDelayTask == null) {
            LocalePickerFragment.this.mDelayTask = new DelayTask();
            LocalePickerFragment.this.mDelayTask.executeOnExecutor(AsyncTask.THREAD_POOL_EXECUTOR, new Void[0]);
        }
    }
};
```
**Identical shape to OS3's version, down to the unused `z` parameter.** `finishSetup()` (lines 325-354) runs
unconditionally after the `DelayTask`, same as OS3: no dialog, `setResult(-1)`, `finish()`. On the `system_server`
side, `MiuiInitServer.initCustEnvironment()`/`InitCustEnvironmentTask`
(`cmp_os1/jadx_src/miui-services.os1/sources/com/miui/server/MiuiInitServer.java:94-132,147-...,254-271,282-...`)
is structurally the same Binder-call → background-`Thread` → `iMiuiInitObserver.initDone(ret)` pattern as OS3's
(`InitCustEnvironmentTask.run()` at line 104-112 calls `iMiuiInitObserver.initDone(ret)` at line 109, exactly the
same discarded-boolean shape as §12.1's quote). **So this question from the task is answered explicitly: no, this
OS1 build's Provision region/locale-picker flow does NOT branch on the `MiuiInitServer`-equivalent's result any
differently than OS3 — both builds discard it identically.** This part of the OOBE mismatch-signal story is
unchanged between the two firmware versions; the difference this update found is entirely in `SystemServerImpl`,
not in Provision's own code.

### 13.5 Verdict

**(a) CONFIRMED a real, concrete implementation difference between OS1.0.2.0 (Android 14, Dec 2024) and
OS3.0.303.0 (Android 16, Oct 2026) — but the difference is the opposite shape from the task's framing, and it
resolves the architectural contradiction differently than hypothesized:**

- **Not found:** an OS1 implementation that shows an in-system `Activity`/`AlertDialog` after a normal boot, or
  that gates the region/mismatch check behind a post-AMS boot-phase callback. `enforceVersionPolicy()` in OS1 is
  called from exactly the same place as OS3 — `SystemServerImpl`'s constructor, itself invoked from the same
  `SystemServerStub.get()` → `MiuiServicesRouter.init()` → literal first line of `SystemServer.main()` chain
  §10 already traced line-by-line for OS3 — so wherever this function fires in OS1, it fires at the exact same
  architecturally-pre-AMS/pre-PMS/pre-WMS point as OS3. **Whatever a real device running this OS1 build shows
  mid-OOBE, it is not this function reaching UI code: no AMS exists at that point on this build either.**
- **Found instead, the real difference:** OS1.0.2.0 (Android 14, Dec 2024) **does not yet contain** the
  `isLockRegion()`/WATU unconditional check that OS3.0.303.0 (Android 16, Oct 2026) has — zero occurrences of
  `lock_region`/`isLockRegion`/`WATU` anywhere in this build's `miui-services.jar`. Every check OS1's
  `enforceVersionPolicy()` does contain is gated behind `"locked".equals(ro.secureboot.lockstate)`, with no
  exception — unlike OS3, where the WATU check alone bypasses that gate. **On the owner's actual device
  (unlocked bootloader), this function is a complete no-op on this OS1 build: it logs one line and returns before
  reaching any check, any BCB write, or any reboot.** This is a materially different, and more complete, answer
  than "same condition, different UI": on this specific firmware, with this specific bootloader state, the
  mechanism this whole report traced for OS3 **cannot execute its body at all.**
- **Confirmed unchanged between the two builds:** Provision's own OOBE region-check
  (`MiuiInitServer.initCustEnvironment()` → `LocalePickerFragment.mMiuiInitObserver.initDone(boolean)`) is
  structurally identical in both builds and discards its result identically in both — this is not where the
  difference lives.
- **What remains unresolved, stated precisely:** this update conclusively rules the OS3-style `SystemServerImpl`
  mechanism **out** as the source of the owner's real OS1-device "软件版本不匹配"/ANR'd-开机引导 observation (it
  cannot fire with this build's code and this device's unlocked-bootloader state), and conclusively rules
  Provision's own traced OOBE code path out too (identical, dead-end discard, same as §12 found for OS3). Both of
  the two concrete, code-level mechanisms this entire report series has found are now eliminated **for the actual
  firmware and device state the owner is really running.** The owner's real screen therefore still has no
  corresponding code path identified in either `com.android.provision` or `system_ext/framework/miui-services.jar`
  on this OS1.0.2.0 build, in this update or any prior one. No changelog, release note, or code comment explaining
  *why* Xiaomi added the `isLockRegion()`/WATU mechanism between these two builds was found in either decompile
  (neither jar/apk carries changelog-style comments; this is a binary-only firmware pull, not a source tree with
  commit history) — this cannot be answered from what this repo has.

### 13.6 Housekeeping

Per this task's scope: nothing under the existing `apks_out/`, `jadx_src/`, `bundle/`, `out/`, or any other
established project artifact was left modified — the one accidental overwrite (§13.1) was caught and reverted by
re-pulling OS3 through the same unmodified CI job before this report was finalized. The OS1 extraction and
decompile live entirely under the new `cmp_os1/` directory. The large extracted/decompiled trees
(`cmp_os1/apks_out_os1/`, `cmp_os1/jadx_src/`) are **not** committed to git (matching this repo's own
"CI scripts and recipes only. No firmware is stored in this repository" rule, and `apks_out/`'s existing
`.gitignore` precedent) — only this report section and a short manifest of what was extracted
(`cmp_os1/MANIFEST.md`: source URL, byte sizes, SHA-256 hashes, jadx exit codes) are committed.

## 14. Update 2026-12-27 (continued): full-firmware byte-level scan of the actual OS1.0.2.0 build

**Why this update exists:** section 13 pulled and decompiled only the two files sections 8-12 already fully
characterized for OS3 (`Provision.apk`, `system_ext/framework/miui-services.jar`) from the OS1.0.2.0 build the
owner's real device actually runs. It never ran this project's own whole-firmware byte-level scanner
(`ci/mmscan.py`/`ci/mmscan_job.sh`, the exact tool that found the OS3 `isLockRegion()`/WATU mechanism in section 8)
against OS1 at all — every `mmscan.py` run referenced anywhere in sections 1-13 was against the OS3 tree. Since the
owner's device was confirmed disconnected from any network throughout, whatever produces the real screen must be
static content already present in this exact OS1.0.2.0 image, so this update closes that gap: a complete,
every-partition, every-file, every-APK/JAR/dex/so byte scan of OS1.0.2.0 itself, plus a full project-convention
"bundle" extraction of the same image into `cmp_os1/`, using this project's own existing tooling exactly as every
prior section insisted on, pointed at a different `firmware_url` input and nothing else.

### 14.1 Full-partition extraction into `cmp_os1/` — point 1 of this task

This project's own `ci/extract.sh` (dispatched via `.github/workflows/lab.yml`'s `mode=extract` job, **unmodified** —
no workflow file, CI script, or `analysis/apks_list.txt` entry touched) is the exact pipeline that produced the
main project's own `bundle/` for OS3: download → `simg2img`/`lpunpack` the dynamic-partition `super.img` → mount
every `*_a.img` read-only → walk every mounted partition with `ci/extract_bundle.py` (file list + SHA-256 for every
entry, manifest dump for every APK, URL/host/tracker scan of every APK's `classes*.dex`/`resources.arsc` and every
framework JAR) → also unpack `boot`/`vendor_boot` ramdisks and dump `avb`/firmware-blob version strings → pack as
`bundle.tar.gz`. Dispatched exactly as section 13.1 dispatched `mode=apks`, same OS1 URL:
```
gh workflow run lab.yml --ref main -f mode=extract -f firmware_url="https://bkt-sgp-miui-ota-update-alisgp.oss-ap-southeast-1.aliyuncs.com/OS1.0.2.0.UGUINXM/flame_in_global_images_OS1.0.2.0.UGUINXM_20241216.0000.00_14.0_in_efb97b7c6e.tgz"
```
Run `52117946544`, completed successfully. Confirmed from `bundle_os1/meta/stage_log.txt`, **all seven** dynamic
partitions this device's `super.img` contains were mounted and fully walked — not a subset, not just the two files
section 13 pulled:
```
mounted mi_ext (erofs)   mounted odm (erofs)        mounted product (erofs)   mounted system (erofs)
mounted system_ext (erofs)   mounted vendor (erofs)   mounted vendor_dlkm (erofs)
mi_ext: entries=112    odm: entries=186    product: entries=1789   system: entries=3616
system_ext: entries=2730   vendor: entries=4364   vendor_dlkm: entries=292
total apk=394 jar=207 elf=464
```
13,089 total filesystem entries across the 7 partitions; 394 APKs + 207 framework/javalib JARs + 464 native
`bin`/`sbin`/`xbin` ELF binaries individually manifest-parsed/scanned (only 4 manifest errors, all pre-existing
zero-byte placeholder APKs — `Calendar`, `messaging`, `Contacts`, `MtkCalendar` — unrelated to this investigation).
`boot`/`vendor_boot` ramdisks were also unpacked (`bundle_os1/boot/`), and firmware-blob version strings
(`xbl_s`/`xbl_s_devprg_ns`/etc.) dumped (`bundle_os1/fw/`), matching the same stage 5-6 steps the main OS3 `bundle/`
already has. Downloaded and extracted to `cmp_os1/bundle_os1/` (11.8 MB compressed artifact, ~58 MB of text/manifest
tree once unpacked — the same "text-only + hash/manifest inventory" shape as the main project's existing `bundle/`,
not raw partition images, matching this repo's own "no firmware stored in this repo" convention). `cmp_os1/`'s
existing `apks_out_os1/`/`jadx_src/` from section 13 are untouched; nothing under `apks_out/`, `jadx_src/`,
`bundle/`, or `out/` (the OS3 artifacts) was touched by this run.

### 14.2 Whole-firmware byte-level identifier scan — point 2 of this task

`ci/mmscan.py`/`ci/mmscan_job.sh` already mount **every** partition via the same `ci/prep_mount.sh` used above and
walk the **entire** mounted tree byte-for-byte (every `classes*.dex`/`.so` member inside every `.apk`/`.jar`/`.zip`,
plus every other plain file) — so, unlike `apks_job.sh`, it was never limited to `apks_list.txt`'s ~38 named files.
Its hardcoded pattern set already covers 7 of the 9 token patterns this task asked for
(`lock_region`, `WATU`, `show_version_mismatch`, `software_version_mismatch`, `software_account_mismatch`,
`region_lock`, `version_mismatch`), but not the literal `customized.region` token or the literal screen-text
fragments (English original or Chinese). To add those **without touching the committed `ci/mmscan.py`/
`ci/mmscan_job.sh` on `main`**, a scratch git branch (`os1-mmscan-ext-tmp`) was created containing only two new,
non-overlapping files (`ci/mmscan2.py`, a byte-for-byte copy of `ci/mmscan.py` with the pattern list extended; and
`ci/mmscan2_job.sh`, an identical copy of `ci/mmscan_job.sh` pointed at it) plus one new `mmscan2` job in
`.github/workflows/lab.yml` that calls them — the same read-only walk/zip logic, nothing else changed. Dispatched
against that scratch branch, same OS1 URL:
```
gh workflow run lab.yml --ref os1-mmscan-ext-tmp -f mode=mmscan2 -f firmware_url="https://bkt-sgp-miui-ota-update-alisgp.oss-ap-southeast-1.aliyuncs.com/OS1.0.2.0.UGUINXM/flame_in_global_images_OS1.0.2.0.UGUINXM_20241216.0000.00_14.0_in_efb97b7c6e.tgz"
```
Run `52117932364`, completed successfully, downloaded to `cmp_os1/mmscan2_out/`. **After the run finished and its
artifact was downloaded, the scratch branch was deleted both locally and on `origin` (`git push origin --delete
os1-mmscan-ext-tmp`) and was never merged into `main`** — `ci/mmscan.py`, `ci/mmscan_job.sh`, and
`.github/workflows/lab.yml` on `main` are byte-identical to before this update; `git log`/`git status` on `main`
confirm no residual change. The extended pattern set used:
```
software_version_mismatch, software_account_mismatch, show_version_mismatch, show_device_mismatch,
version_mismatch, device_mismatch, lock_region, region_lock, WATU, countrycode, customized\.region,
"isn't supported by your device", "Contact your sales agent",
软件版本不匹配, 不可知风险, 联系经销商, 该设备与软件版本不匹配   (UTF-8 byte-literal, not transliterated)
```
Scan coverage, quoted from `cmp_os1/mmscan2_out/summary.txt`: **9,454 plain files** (every non-media regular file
across all 7 mounted partitions) **+ 603 APK/JAR/ZIP containers with 1,471 `classes*.dex`/`.so` members extracted
and scanned from inside them** (4 zip-open failures, all pre-existing corrupt/placeholder archives, not relevant
files) — **10,057 total scanned items**, the same every-partition, every-container scope `ci/mmscan.py` has always
had, now run for the first time against OS1.0.2.0 instead of OS3. Separately, grepped `cmp_os1/bundle_os1/boot/`
(the unpacked `boot`/`vendor_boot` ramdisk text content from §14.1, which `mmscan2` does not itself walk since
`prep_mount.sh` only mounts `super.img`'s partitions, not the raw `boot.img`/`vendor_boot.img` ramdisks) and
`cmp_os1/bundle_os1/fw/` (dumped bootloader/firmware-blob version strings) for the same pattern set by hand:
**zero matches in either** (one incidental, unrelated `"Mismatch between fuse detect and pmic detect"` PMIC-driver
log string in `xbl_s`/`xbl_s_devprg_ns`, nothing resembling this screen). Between `mmscan2`'s scan of all 7 mounted
partitions and this manual check of the boot-ramdisk/firmware-blob text, **every byte of this image's extracted
content has now been searched** for all 9 requested patterns plus the two extra ones already in `ci/mmscan.py`.

**Full result**, `cmp_os1/mmscan2_out/summary.txt`:
```
{'countrycode': 79, 'customized.region': 91, 'lock_region': 27, 'show_version_mismatch': 2,
 'software_account_mismatch': 2, 'software_version_mismatch': 2, 'version_mismatch': 30}
```
**Zero hits, anywhere in all 10,057 scanned items plus the manually-checked boot ramdisk/firmware-blob text, for:
`WATU`, `region_lock`, `device_mismatch`, `show_device_mismatch`, the literal English phrases `"isn't supported by
your device"`/`"Contact your sales agent"`, and all four literal Chinese fragments
(`软件版本不匹配`/`不可知风险`/`联系经销商`/`该设备与软件版本不匹配`).** The full hit list is committed as
`cmp_os1/mmscan2_out/hits.tsv` (non-binary, 235 rows) alongside this report section for direct inspection.

### 14.3 Every hit accounted for — none is a new, unexplained trigger

- **`countrycode` (79 hits):** generic telephony/locale/registration string-table tokens scattered across dozens of
  unrelated apps (`BluetoothExtension`, `MiuiDaemon`, `FindDevice`, `Settings`, `GmsCore`, `Meet`, `Messages`,
  `YouTube`, `TeleService`, `product/usr/srec/en-US/*.config` speech-recognition grammars, `camera.qcom.so`,
  `sigma_dut`, `vendor/build.prop`'s `ro.boot.wificountrycode`) — the exact same "generic/expected, filtered out"
  category section 8 already established for this token on OS3. **Consistent with section 13, skip.**
- **`customized.region` (91 hits):** the bare property-name string `ro.miui.customized.region` (and its
  `ro.vendor.miui.customized.region` whitelist sibling in `system_ext/etc/cust_prop_white_keys_list`), referenced
  as plain string-table data by ~40 unrelated APKs/JARs/native `.so` libs/config files across every partition
  (`miui-framework.jar`, `miui-services.jar`, `miui-telephony-common.jar`, `miui-wifi-service.jar`,
  `libaudioflingerimpl.so`, `libcustbootanimationimpl.so`, `AuthManager`, `CarrierConfig`, `Settings`, dozens of
  `product`/`mi_ext` global apps, `services.jar`, `libbootanimation.so`, etc.) — this is simply the OS-wide
  cust-variant-plumbing property name, read by many components for ordinary customization purposes, exactly as
  §12.6 already classified it (software/firmware-side, not a fuse). Critically: **OS1's own `enforceVersionPolicy()`
  (quoted in §13.3) does not read this property at all** — it reads only `ro.boot.hwc`/`ro.product.name`/
  `ro.product.mod_device`. No hit here pairs a `customized.region` read with any of the other mismatch tokens in the
  same file outside `miui-services.jar`'s own already-fully-traced code (§13.3), so this is not a second decision
  site. **Consistent with section 13, skip.**
- **`lock_region` (27 hits):** entirely the already-known false-positive family — `support_face_unlock_region_dom`/
  `support_face_unlock_region_global` face-unlock device-feature-array strings (`miui-framework.jar`,
  `MiuiSystemUI.apk` `classes2-4.dex`, `product/etc/device_features/{blaze,flame}.xml`) and SystemUI's own
  `wallpaper_*_clock_region_*` layout-resource names (lock-screen clock widget positioning, nothing to do with
  device/region security) — the identical two-item false-positive set section 10 Step 3 already identified on OS3.
  **The literal identifier `isLockRegion`/`ro.boot.lock_region` itself: zero occurrences anywhere in this
  10,057-item, 7-partition scan** — not just absent from `miui-services.jar` (already shown in §13.3's direct
  decompile read), but now confirmed absent from **every other file in the entire firmware image** too.
  **Consistent with section 13, skip — and now reinforced firmware-wide, not just within one jar.**
- **`show_version_mismatch` (2 hits):** both already known and explained — the literal `"--show_version_mismatch"`
  BCB-flag string inside `system_ext/framework/miui-services.jar`'s `classes.dex` (the `BcbUtil`/`rebootIntoRecovery()`
  constant, still present in OS1 and still reachable only from the India/CN-vs-Global checks §13.3 already traced,
  themselves gated behind the early `ro.secureboot.lockstate` return) and inside `system/system/bin/init` (the
  `init` binary's own BCB/command-line argument parser recognizing that same flag on the *consumer* side — i.e. what
  would act on the flag if it were ever written, not a second place that writes it). **Consistent with section 13 (the
  first) / section 10 Step 3 (the second), skip.**
- **`software_account_mismatch` / `software_version_mismatch` (2 each):** exactly `Provision.apk`'s own dead
  `R.string` field names in `classes.dex`, byte-identical to section 13.2's already-fully-traced dead resource.
  **Consistent with sections 2-4/13.2, skip.**
- **`version_mismatch` (30 hits):** overwhelming majority (24 of 30) is the unrelated, upstream OkHttp/SLF4J library
  boilerplate string `"http://www.slf4j.org/codes.html#version_mismatch"`, bundled unmodified inside a dozen
  unrelated apps across every partition (`Gmail2`, `MIUIFileExplorerGlobal`, `MiLinkGlobal`, `mi_connect_service`,
  `MiGalleryLockScreenGlobal`, `MiMediaEditor`, `MIUIGalleryGlobal`, `MIDrop`, `MISTORE_OVERSEA`,
  `MiuiCalendarGlobal`, `com.google.android.ondevicepersonalization.apex`'s own bundled OkHttp copy) plus GmsCore's
  own unrelated `FsaOutOfSyncContactsFix__mark_data_version_mismatched_contacts_as_dirty_enabled` contacts-sync flag
  and the Clang/LLVM AddressSanitizer runtime's own internal `__asan_version_mismatch_check_v8`/`_v9` symbols
  (`libclang_rt.asan-{arm,aarch64}-android.so`, `libLLVM_android.so`) — all generic third-party/toolchain strings
  with zero relation to this screen, plus `init`'s own `"--version_mismatch"` BCB-parser token (consumer side,
  same category as above). **The one genuinely new (not previously quoted in this report), but non-triggering,
  finding:** `vendor/etc/recovery-resource.dat` literally embeds three localized PNG filenames —
  `res/images/ch/version_mismatch.png`, `res/images/en/version_mismatch.png`, `res/images/jp/version_mismatch.png`
  (each appearing twice — a local file header and a central-directory entry of the zip-format resource archive) —
  confirming recovery's own themed UI genuinely ships a "version_mismatch" **graphic**, in Chinese, English, and
  Japanese, inside this exact OS1.0.2.0 vendor partition. This *strengthens* section 8's conclusion that recovery's
  native UI is the actual renderer whenever this mechanism does fire — it does not identify a new trigger, since
  reaching this image still requires the BCB write + `reboot,recovery` that §13.3 already proved cannot happen on
  this build with this device's bootloader state. **Consistent with section 8, reinforces it, skip as a trigger.**

### 14.4 Verdict

**This scan was genuinely exhaustive, and it found no new trigger.** Scope, stated precisely so it can be checked:
all 7 dynamic partitions this device's firmware ships (`mi_ext`, `odm`, `product`, `system`, `system_ext`, `vendor`,
`vendor_dlkm` — the complete `super.img`, not a subset), every one of 13,089 filesystem entries hashed/inventoried
(§14.1) and every one of 10,057 scanned items — 9,454 plain files plus 1,471 `classes*.dex`/`.so` members pulled out
of 603 APK/JAR/ZIP containers (§14.2) — byte-scanned for 16 patterns (the project's original 7 plus 9 more this
task specified), with the `boot`/`vendor_boot` ramdisk text and firmware-blob version strings additionally checked
by hand. Not scanned by this pass, stated as a scope boundary rather than glossed over: the raw, non-filesystem
content of `boot.img`/`vendor_boot.img`/`dtbo.img`/`vbmeta*.img` *outside* their already-unpacked ramdisk/text
content (binary boot-image headers, kernel binary itself, DTB blobs) — the same boundary every prior `mmscan`
run in this report has always had, not a new gap introduced here — and `resources.arsc` compiled-resource **values**
inside APKs (`mmscan`/`mmscan2` only scan `classes*.dex`/`.so` zip members by design; this is why Provision's dead
Chinese/English *string values* were originally found via a dedicated `jadx --with-res` decompile in sections 2/13.2,
not via `mmscan` — the resource **name** tokens that do live in `classes.dex`, e.g. `software_version_mismatch`,
are what `mmscan`/`mmscan2` catch, which is exactly how this scan re-found and re-confirmed that same dead resource
here too).

Every single hit produced by this scan is individually accounted for in §14.3, and every one of them is either
(a) already fully explained by sections 2-13 (Provision's dead resource; `miui-services.jar`'s `BcbUtil`/`init`
BCB-flag-string consumer pair; the face-unlock/wallpaper-clock false-positive `*region*` strings), or (b) a
generic, unrelated third-party/toolchain string with no code path anywhere near a mismatch decision (SLF4J, GmsCore
contacts sync, ASAN runtime, speech-recognition grammars, camera/Wi-Fi driver strings), or (c) the recovery-UI
localized PNG filenames, which reinforce rather than contradict section 8's already-identified (but, per §13.3,
inert-on-this-build) renderer. **Zero hits for `WATU`, `region_lock`, `device_mismatch`, `show_device_mismatch`,
the literal English screen text, or any of the four literal Chinese screen-text fragments, anywhere in this firmware
image outside the single already-known dead Provision.apk resource.** Combined with section 13.3's direct-decompile
finding that OS1.0.2.0's `SystemServerImpl.enforceVersionPolicy()` does not contain `isLockRegion()`/the WATU branch
at all, and now reinforced by this firmware-wide byte scan finding that identifier **nowhere else in the image
either**, this update does not change the report's governing conclusion: **the real, live mechanism behind the
owner's actual on-device screenshot — on the OS1.0.2.0 build this project confirmed is genuinely flashed on that
device, with that device confirmed offline throughout — is still not present as static dex/so/native-binary/ARSC
content findable by any tool this project has, including this exhaustive one.** This is not a repeat of section
13's narrower two-file pull: every partition and every file was scanned this time, and it changed nothing about the
verdict. The residual possibilities are the same ones sections 10-13 already named and did not newly narrow further
here: a different build of `Provision.apk` than the one decompiled (§12.7's hypothesis (a), unchanged), content
inside `resources.arsc` that is referenced only by a call site this static analysis still cannot connect (§3/§12.3's
dynamic-`getIdentifier()` hunts already found none, repeated and reconfirmed indirectly by this scan's zero hits on
the literal Chinese/English text anywhere else), or something genuinely outside what any static firmware-image scan
can show at all (server-delivered GMS/Dynamite module code, per §11 Step 2 — categorically unreachable from a
firmware pull no matter how exhaustive).

### 14.5 Housekeeping

Per this task's scope: `bundle/`, `jadx_src/`, `apks_out/`, `out/`, and every other existing OS3 project artifact
were not touched. `ci/mmscan.py`, `ci/mmscan_job.sh`, and `.github/workflows/lab.yml` on `main` are unchanged from
before this update — the two new scan files and the one new workflow job used to add the extra patterns existed
only on the scratch branch `os1-mmscan-ext-tmp`, which was deleted (both locally and on `origin`) immediately after
its one run completed and was never merged. This update's own new material lives under `cmp_os1/`
(`cmp_os1/bundle_os1/` — the full 7-partition extraction, §14.1; `cmp_os1/mmscan2_out/` — the full scan output,
§14.2) alongside the existing `cmp_os1/apks_out_os1/`/`cmp_os1/jadx_src/` from section 13. Matching this repo's own
"CI scripts and recipes only, no firmware stored in this repository" rule and the `apks_out/`/`bundle/` `.gitignore`
precedent: `cmp_os1/bundle_os1/` (large extracted tree) and the downloaded workflow-artifact zips
(`cmp_os1/extract_dl/`, `cmp_os1/mmscan2_dl/`) are **not** committed. `cmp_os1/mmscan2_out/hits.tsv` and
`summary.txt` (small, non-binary, the direct evidence for §14.3's per-hit accounting) **are** committed alongside
this report section, together with `ci/mmscan2.py`'s pattern list reproduced in §14.2 above so the exact scan that
produced them is fully reproducible without needing the now-deleted scratch branch.

## 15. Methodology audit: decompile completeness, dynamic dex payloads, split-APK completeness

**Why this update exists:** sections 1-14 repeatedly re-ran the same keyword/string searches (exact screenshot
text, resource names, literal/hex/decimal resource IDs, `getIdentifier()` call sites, `mmscan`'s byte-pattern
sweep) against the same decompiles, and all converged on "the condition the owner is observing has no live caller
in any decompiled APK." This update does not repeat any of those searches. It instead audits three concrete,
previously-unchecked *methodology* blind spots that could make that "no caller found" conclusion itself wrong
regardless of how many times the string search is repeated: (1) whether jadx's decompile of `Provision.apk` is
actually complete, checked against ground truth read directly from the dex headers, not jadx's own exit status;
(2) whether `Provision.apk` (and, time permitting, three other first-boot-adjacent packages) carries a secondary,
dynamically-loaded dex payload or a custom `ClassLoader` that would hide code from a static jadx pass entirely;
(3) whether the `Provision.apk` this entire report series decompiled is actually the complete package, or a base
split with sibling splits/overlays never pulled. Audited against both `jadx_src/com.android.provision.withres/`
(OS3.0.303.0, this project's CI target) and `cmp_os1/jadx_src/com.android.provision.os1.withres/` (OS1.0.2.0, the
build actually flashed on the owner's real test device, per section 13), plus
`jadx_src/com.google.android.setupwizard.withres/` and, where the raw APK was available, `com.android.updater`
and `com.miui.core`.

### 15.1 Check 1 — decompile completeness: ground-truth dex class list vs. jadx's emitted `.java` files

**Method:** rather than trust jadx's own `exit_code`/summary line (already known to report "finished with errors"
as normal behaviour for both these APKs, per sections 6 and 13.1), a standalone dex-header parser was written
(`analysis/tmp_dex_classlist.py`, reads the DEX header's `class_defs_off`/`class_defs_size` directly and resolves
each `class_idx` through `type_ids`→`string_ids`, with no dependency on jadx, `dexdump`, or `baksmali`) and run
against `classes.dex` extracted straight from each original `Provision.apk`:

| Build | `Provision.apk` dex files | Total dex `class_defs` (whole apk) | `.java` files jadx emitted under `sources/` |
|---|---|---|---|
| OS3.0.303.0 | `classes.dex` only (no multidex) | **5,474** | **2,365** |
| OS1.0.2.0 | `classes.dex` only (no multidex) | **3,828** | **1,611** |

(`.java` file count exceeds a naive "class count after stripping inner-class `$` suffixes" because jadx emits some
classes whose outer type has no dex `class_def` of its own — see FidSigner below — as their own literal,
`$`-containing filename rather than merging them; this is expected jadx behaviour, not evidence of either
completeness or incompleteness by itself, which is why this check goes one level deeper, into Provision's own
package specifically.)

**Narrowed to `com/android/provision/*` — the same package as `DefaultActivity`/`LocalePickerFragment` already
examined in sections 2-4 and 12-13, exactly where a sibling caller would most plausibly hide:**

| Build | dex `class_defs` starting `Lcom/android/provision` | Unique names after stripping at first `$` | `.java` files present at that path | "Missing" |
|---|---|---|---|---|
| OS3.0.303.0 | 721 | 264 | 249 | 15 |
| OS1.0.2.0 | 516 | 174 | 172 | 2 |

**Every one of these 17 "missing" entries was individually resolved against the raw dex, not left as a gap:**

- **OS3's 15 "missing" classes are all identically-shaped, empty, synthetic marker classes** — confirmed by
  dumping each one's `class_def` directly (`analysis/tmp_dex_dump_class.py`, reads `access_flags`, `superclass_idx`,
  and `class_data_item`). Three dumped in full as examples
  (`Lcom/android/provision/activities/SubScreenActivity-IA;`, `Lcom/android/provision/ble/BleManager-IA;`,
  `Lcom/android/provision/utils/MccHelper-IA;`), all three byte-for-byte the same shape: `access_flags=0x1401`
  (`ACC_PUBLIC | ACC_ABSTRACT | ACC_SYNTHETIC`), `superclass=Ljava/lang/Object;`, and **`class_data_off=0` — zero
  static fields, zero instance fields, zero direct methods, zero virtual methods.** A class with no fields and no
  methods cannot execute any logic, read any property, or call any other method; it cannot be the hiding place for
  a caller. These are a known build-tool artifact (an empty same-named `-IA` marker type sitting next to the real
  class, left behind by whatever merge/optimization pass produced this dex) — confirmed empty by direct inspection,
  not assumed empty because jadx skipped them. All 15 are bare, non-nested class names (confirmed by re-filtering
  for `-IA` suffix with no `$` anywhere in the name) — they are not variants of an already-examined class that got
  merged elsewhere; they are freestanding and inert. Raw list: `cmp_os1/section15_evidence/provision_os3_dex_classlist_filtered.txt`
  (all 721 OS3 entries, `-IA` markers included, diffable against the 249 present `.java` files).
- **OS1's 2 "missing" classes are both artifacts of the "strip at first `$`" heuristic itself, not real gaps:**
  - `com/android/provision/R` has **no bare `Lcom/android/provision/R;` class_def in the dex at all** — confirmed
    by a direct byte-search of `classes.dex` for `Lcom/android/provision/R` substrings: only `R$anim;`, `R$array;`,
    `R$bool;`, `R$color;`, `R$dimen;`, `R$drawable;`, `R$id;`, `R$integer;`, `R$layout;`, `R$plurals;`, `R$raw;`,
    `R$string;`, `R$style;`, `R$styleable;`, `R$xml;` exist as types. Each of those 14 **does** have its own
    correctly-named `.java` file present (`R$anim.java` … `R$xml.java`, confirmed by directory listing) — there is
    simply no bare "R.java" to find because the dex never defined one.
  - `com/android/provision/utils/FidSigner` has **no bare `Lcom/android/provision/utils/FidSigner;` class_def**
    either — only its inner exception type (`Lcom/android/provision/utils/FidSigner$FidSignException;`) and its
    sibling implementation class (`Lcom/android/provision/utils/FidSignerImpl;`) are actually defined in this dex
    (the bare `FidSigner` interface itself was evidently merged/inlined away upstream of this build, before this
    dex was produced). jadx correctly emitted the one class that *is* defined, under the literal filename
    `FidSigner$FidSignException.java` — present and confirmed by directory listing, not missing.
  - OS1's equivalent 22 `-IA` marker classes (same empty shape as OS3's) are **all** nested under an already-present
    outer `.java` file (e.g. `LocalePickerFragment$DelayTask-IA;` sits under the present `LocalePickerFragment.java`)
    — **zero bare, top-level `-IA` markers exist in OS1's `com.android.provision` package at all**, confirmed by
    the same no-`$` filter. Raw list: `cmp_os1/section15_evidence/provision_os1_dex_classlist_filtered.txt`.

**Verdict: clean — no real blind spot.** Every dex-defined class in `com.android.provision`, on both the project's
OS3 target and the owner's actual OS1 firmware, is accounted for: either present as its own `.java` file, present
under a `$`-literal filename, or confirmed by direct dex-header inspection to be a structurally inert, empty
marker type incapable of holding a caller. There is no missing or stub-only sibling class anywhere in Provision's
own package on either build. This closes the specific concern that a hidden `DefaultActivity`/`LocalePickerFragment`
sibling could have been silently dropped by jadx.

### 15.2 Check 2 — secondary/dynamically-loaded dex payloads and custom `ClassLoader` usage

**`assets/`/`res/raw*` byte scan (dex-magic + unusually-large/unlabeled-file heuristic, `analysis/tmp_scan_assets.py`):**

| APK | assets+res/raw entries scanned | dex-magic (`64 65 78 0A 30 33 35 00`) hits | other flagged (large/unknown-ext) |
|---|---|---|---|
| OS3 `Provision.apk` | 65 | 0 | 1 — `assets/pinyinindex.idf`, 54,199 bytes |
| OS1 `Provision.apk` | 40 | 0 | 1 — `assets/pinyinindex.idf`, 54,199 bytes (identical size, both builds) |
| OS3 `SetupWizard.apk` | 12 | 0 | 0 |

`pinyinindex.idf`'s own header is `49 44 46 20 00 00 00 02` (literal ASCII `"IDF "` + a version word) — its own
file-format magic, not dex's, and the name/size/content are consistent with a bundled Chinese-pinyin search index
(used by Provision's locale/IME pickers), identical byte-for-byte in size across both firmware generations. **No
file anywhere in either build's `Provision.apk` or OS3's `SetupWizard.apk` carries dex magic bytes outside the
declared `classes.dex` itself.**

**Custom `ClassLoader` / reflective-loader grep**, across `jadx_src/com.android.provision.withres/sources`,
`cmp_os1/jadx_src/com.android.provision.os1.withres/sources`, `jadx_src/com.google.android.setupwizard.withres/sources`,
`jadx_src/com.android.updater/sources`, and `jadx_src/com.miui.core/sources` (patterns: `DexClassLoader`,
`PathClassLoader`, `InMemoryDexClassLoader`, `.loadClass(`, `defineClass(`, `extends ClassLoader`/`new ClassLoader`):

- **`DexClassLoader` / `InMemoryDexClassLoader`: zero matches in any of the five packages.**
- **`dalvik.system.PathClassLoader` construction — found, and traced to a known, unrelated target:**
  `miuix/device/DeviceUtils.java` and `miuix/animation/utils/DeviceUtils.java` (both bundled inside
  `Provision.apk`'s own dex via the shared `miuix` UI library, present byte-for-byte in both OS3's and OS1's
  decompile) construct `new PathClassLoader("/system_ext/framework/MiuiBooster.jar", ClassLoader.getSystemClassLoader())`
  and then `pathClassLoader.loadClass("com.miui.performance.DeviceLevelUtils")` /
  `"com.miui.performance.ComputilityLevelUtils")`. The same pattern, same two target class names, appears in
  `com.android.updater`'s obfuscated `p098x2/a.java`, trying `/system_ext/framework/MiuiBooster.jar` then falling
  back to `/system/framework/MiuiBooster.jar`. **This is exactly the loader-side signature this task asked to hunt
  for, and it is real** — but it was traced to its actual target, not left as a bare hit: `MiuiBooster.jar` is
  already fully decompiled in this repo (`jadx_out_miuibooster/sources/com/miui/performance/{DeviceLevelUtils,
  ComputilityLevelUtils}.java` both exist there), and a full-text grep of that entire decompile for
  `mismatch`/`lock_region`/`customized.region`/`version_mismatch` returns **zero matches**. This is a shared
  device-performance-tier classification helper (used by miuix's animation/UI-affordance code to decide which
  effects to enable on lower-end hardware), loaded via `PathClassLoader` because it lives in a separate
  system-framework jar rather than because anyone is hiding logic from static analysis. Confirmed benign, but
  correctly flagged and traced rather than ignored, per this task's own standard for this finding.
- **Ordinary reflective `Context.getClassLoader().loadClass(String)` call sites** — found scattered through
  AndroidX/miuix library code bundled in Provision's dex (`androidx/window/layout/SafeWindowLayoutComponentProvider.java`,
  `androidx/appcompat/app/AppCompatDelegateImpl.java`, `com/google/protobuf/{Descriptors,GeneratedMessage}.java`,
  `miuix/{preference/DropDownPreference,preference/TextPreference,flexible/template/TemplateFactory,
  androidbasewidget/widget/StateEditText}.java`) and in `com.miui.core` (`StateEditText.java`, same library). Every
  one of these loads a class name that is itself a compile-time string literal pointing at another class already
  present in this same decompile (window-extensions API-detection, AppCompat view-inflater customization,
  protobuf descriptor self-reference, preference-widget/text-provider class substitution) — none constructs a
  loader pointed at attacker-controlled or externally-fetched bytecode, and none is anywhere near
  `software_version_mismatch`/region logic.
- `com.google.android.setupwizard.withres`: **zero** `PathClassLoader`/`DexClassLoader`/custom-`ClassLoader`
  construction of any kind (consistent with, and now double-checked against, section 11's separate finding that
  its only Dynamite-loading path goes through `createPackageContext()` + GMS's own chimera provider, not a raw
  `ClassLoader`).

**Verdict: a real loader-side pattern exists (`PathClassLoader` loading `MiuiBooster.jar`), and it was correctly
named rather than hand-waved — but it comes back clean.** It was traced to its actual, already-decompiled target
class, which contains none of this screen's vocabulary. No secondary/encrypted/high-entropy dex payload, and no
`DexClassLoader`/`InMemoryDexClassLoader`-style evasive loader, was found in `Provision.apk` (either build),
`SetupWizard.apk`, `com.android.updater`, or `com.miui.core`.

### 15.3 Check 3 — is `Provision.apk` a complete package, or part of a split/overlay set?

**Split-APK/AAB structure, checked directly against both builds' full partition file listings and manifests:**
neither `jadx_src/com.android.provision.withres/resources/AndroidManifest.xml` nor
`cmp_os1/jadx_src/com.android.provision.os1.withres/resources/AndroidManifest.xml` carries an `isFeatureSplit`,
`configForSplit`, or `split=` attribute on `<manifest>` (both manifests' full top-level attribute lists were read;
neither attribute exists, on either build). The firmware-wide filelist hash manifests confirm the same conclusion
from the other direction — `bundle/filelists/system_ext.tsv` (OS3) and
`cmp_os1/bundle_os1/filelists/system_ext.tsv` (OS1) each list exactly **one** `/priv-app/Provision/Provision.apk`
file, with only a `lib/` (native-library symlinks) and `oat/arm64/Provision.{odex,vdex}` (ART ahead-of-time
compilation artifacts, not alternate splits) alongside it — no `base.apk`, no `config.*.apk`, no `split_*.apk`
sibling exists in that directory on either build. **`Provision.apk` is not, and was never, part of an Android App
Bundle/split-APK set on either firmware.**

**But a *different* kind of sibling package was found — a runtime resource overlay (RRO) targeting
`com.android.provision` — which no prior section of this report ever searched for, because jadx-decompiling
`Provision.apk` itself cannot surface a package that overlays its resources from outside:**

A full re-check of both builds' overlay inventories (`bundle/manifests/*/overlay/*.apk.txt` for OS3,
`cmp_os1/bundle_os1/manifests/*/overlay/*.apk.txt` for OS1) for any `targetPackage="com.android.provision"` found
**`mi_ext/product/overlay/ProvisionResourceOverlay.apk`, present only in the OS1.0.2.0 build** (the owner's actual
device firmware) — **absent entirely from OS3**, confirmed two ways: it does not appear in `bundle`'s manifest
listing, and OS3's extracted `mi_ext` partition has no `product/overlay` directory at all
(`bundle/tree/mi_ext/product/` contains only `ai/` and `etc/`, listed directly). Its manifest
(`cmp_os1/bundle_os1/manifests/mi_ext/product/overlay/ProvisionResourceOverlay.apk.txt`):
```
package="com.android.provision.resource.overlay"
<overlay android:priority="1000" android:targetPackage="com.android.provision" android:isStatic="true" />
<application android:hasCode="false" android:extractNativeLibs="false" />
```
`hasCode="false"` means this package can only ever change *resource values* in Provision's resource table at
install/boot time — it has no dex of its own to decompile, which is exactly why it was invisible to every one of
sections 1-14's jadx-decompile-based searches no matter how many times they were repeated.

**Pulled and fully inspected, not left as a bare hit:** using this project's own existing CI (`ci/apks_job.sh` via
`.github/workflows/lab.yml`'s `mode=apks` job) with the same "scratch branch → dispatch → download artifact →
delete branch, never merge to `main`" convention section 14 already established for `ci/mmscan2.py`: a branch
`os1-provision-overlay-audit-tmp` was created with exactly one line added to `analysis/apks_list.txt`
(`mi_ext|/product/overlay/ProvisionResourceOverlay.apk`), pushed, and dispatched against the same OS1.0.2.0
`firmware_url` section 13 used. Run `52140183364` completed in 5m1s and pulled:
```
apks_out/apk/mi_ext/product/overlay/ProvisionResourceOverlay.apk   17,062 bytes
sha256 cac6543f90a68462e3034410d0be5e3665676595339e11f9c4de4096cf76be13
```
The branch was deleted both locally and on `origin` immediately after the artifact was downloaded and was never
merged (confirmed: `git status`/`git diff --stat` on `main` show `analysis/apks_list.txt` unchanged, zero diff).

Since `hasCode="false"` means there is no dex to jadx-decompile, its content was dumped directly with this
project's own bundled `tools/build-tools/aapt2.exe dump resources` — and its **entire** resource table is exactly
four entries:
```
type drawable id=01 entryCount=3
  drawable/logo_image        (file) res/*.xml
  drawable/logo_image_poco   (file) res/*.xml
  drawable/logo_image_redmi  (file) res/*.xml
type string id=02 entryCount=1
  string/official_website_real = "hyperos.mi.com"
    (zh-rHK/ug-rCN/zh-rCN/bo-rCN/zh-rTW) "（hyperos.mi.com）"
```
(full dump saved as `cmp_os1/section15_evidence/ProvisionResourceOverlay_os1_aapt2_resources_dump.txt`). This is a
brand-variant boot/OOBE logo overlay (stock Xiaomi vs. POCO vs. Redmi artwork selection) plus a localized HyperOS
website-URL string — **zero overlap with `software_version_mismatch`/`software_account_mismatch` or any
mismatch-adjacent resource name**, and nothing in its four entries is a string, drawable, or layout that could
paint the owner's screen. OS3 presumably folds this brand-logo selection directly into the base `Provision.apk`'s
own resources instead (consistent with OS3 having no such overlay at all), rather than there being any
version-mismatch-relevant divergence between the two builds here.

**Verdict: a real blind spot in *search scope*, closed with a clean result.** No prior section of this report ever
checked for RRO/overlay packages targeting `com.android.provision` — a genuine gap, since an overlay's resource
content is invisible to every jadx-decompile-of-`Provision.apk`-based search this report has ever run, no matter
how exhaustive. One such overlay does exist, and only on the owner's actual OS1.0.2.0 firmware, which made it
worth pulling and fully inspecting rather than assuming away — but its entire, now fully enumerated content is a
cosmetic brand-logo/URL localization change, unrelated to the mismatch screen. `Provision.apk` itself remains
confirmed non-split, complete, and singular on both builds.

### 15.4 Overall verdict for this audit

All three checks were carried through to a concrete, evidence-backed verdict rather than stopped at "no hit found
yet":

- **Check 1 (decompile completeness): clean.** Every dex-defined class in `com.android.provision`'s own package,
  on both OS3 and OS1, is accounted for by direct dex-header ground truth — present as its own `.java` file,
  present under a literal `$`-qualified filename, or confirmed structurally inert (no fields, no methods) by
  reading its raw `class_def`. No missing or stub-only sibling of `DefaultActivity`/`LocalePickerFragment` exists.
- **Check 2 (secondary/dynamic dex payloads): clean, but with one real, correctly-traced loader finding.** No dex
  magic bytes exist anywhere outside each APK's declared `classes.dex`; no `DexClassLoader`/`InMemoryDexClassLoader`
  exists anywhere in the five packages checked. A real `dalvik.system.PathClassLoader` construction loading
  `MiuiBooster.jar` does exist (in Provision's bundled `miuix` library and in `com.android.updater`), exactly the
  kind of loader-side signature this check was designed to catch — but it was traced to its actual target
  (`com.miui.performance.DeviceLevelUtils`/`ComputilityLevelUtils`, already decompiled in this repo) and confirmed
  unrelated to this screen.
- **Check 3 (split/overlay completeness): `Provision.apk` itself is genuinely not a split — but a real,
  previously-unexamined sibling overlay package was found and is worth reporting even though it, too, comes back
  clean.** `mi_ext/product/overlay/ProvisionResourceOverlay.apk`, present only on the owner's actual OS1.0.2.0
  firmware, overlays exactly four resource entries in Provision's table (three brand-logo drawables, one localized
  website-URL string) — fully enumerated, zero relation to the mismatch screen.

**None of the three methodology blind spots this audit was commissioned to check turns out to explain the
owner's real-device observation.** This does not reverse sections 1-14's own "(c) INCONCLUSIVE" bottom line, and
it should not be read as a fourth confirmation that the screen is unreachable — it is a confirmation that the
*specific ways* a static, jadx-based investigation could have missed a real caller (an incomplete decompile, a
hidden second dex payload, or an unexamined sibling split/overlay) are not what is happening here, for the two
packages and two firmware builds this report has access to. The gap sections 10-14 already named and did not
close — a server-delivered GMS/Dynamite module, or a native pre-Android bootloader/EDL-level check, both
categorically outside what any firmware-image pull or static decompile can show — remains the most likely
remaining explanation, unchanged and unnarrowed by this audit.

### 15.5 Housekeeping

Per this task's scope: nothing under `apks_out/`, `jadx_src/`, `bundle/`, `out/`, `cmp_os1/apks_out_os1/`,
`cmp_os1/bundle_os1/`, or any other existing project artifact was modified. `analysis/apks_list.txt` on `main` is
unchanged (verified via `git status`/`git diff --stat` immediately before writing this section) — the one new
entry needed to pull `ProvisionResourceOverlay.apk` lived only on the scratch branch
`os1-provision-overlay-audit-tmp`, which was deleted both locally and on `origin` right after its one run
completed and was never merged, following section 14's own established convention exactly. This audit's own new
material — the dex-header parser scripts, the filtered class lists used in §15.1, and the overlay's manifest/
resource dump used in §15.3 — are committed as small, non-binary evidence files under
`cmp_os1/section15_evidence/`. The pulled `ProvisionResourceOverlay.apk` binary itself, and the full
`apks_out`/`bundle_os1`-shaped download trees this audit produced while fetching it, are **not** committed,
matching this repo's "CI scripts and recipes only, no firmware stored in this repository" rule and the existing
`apks_out/`/`bundle/`/`jadx_src/` `.gitignore` precedent.

## 16. Cross-package IPC trace: who does Provision call, who calls/listens for Provision — and the real trigger, found inside Provision.apk itself, never previously enumerated

**Why this update exists:** the owner's hypothesis for this update was that Provision launches some other,
never-individually-investigated app during the OOBE flow, or some other app launches/monitors Provision, and
*that* app holds the real check. Sections 1-15 repeated string/resource searches and dead-code traces inside
`Provision.apk`'s own package (`com/android/provision/*`) but never systematically enumerated **every** outbound
cross-process call it makes, nor read `DefaultActivity`'s own state-machine wiring for the **OS1.0.2.0**
build specifically (section 12's wiring quote, and section 13.4's locale-picker re-trace, were both taken from —
or only re-verified against — pieces of this flow, never the full `init()` state-wiring method on OS1). This update
does both, as asked, and in the process it supersedes the report's own long-standing "(c) INCONCLUSIVE" verdict:
**the real trigger was found, and it is not a cross-package call at all — it is a second Activity inside
`Provision.apk` itself (OS1.0.2.0 build only) that the state machine inserts right after the OOBE's input-method
step, and it directly titles itself with the exact `software_version_mismatch`/`software_version_mismatch_summary`
strings sections 2-4/13.2 had called dead.**

All work in this section is against `cmp_os1/jadx_src/com.android.provision.os1.withres/` (OS1.0.2.0, the build
actually flashed on the owner's device, per section 13) and `cmp_os1/jadx_src/miui-services.os1/`, cross-referenced
against the project's existing `jadx_src/` (OS3.0.303.0 and the 80+ other already-decompiled packages). No new
firmware pull was required to find the trigger itself (section 16.2 below); one small manifest cross-check
(section 16.4) additionally confirms no previously-undecompiled package needs to be pulled to explain it.

### 16.1 Item 1 — exhaustive outbound-IPC enumeration from `com/android/provision/*` (OS1.0.2.0)

Every `startActivity`/`startActivityForResult`/`sendBroadcast`/`sendBroadcastAsUser`/`bindService`/
`ContentResolver.call`/`ContentResolver.query` call site under
`cmp_os1/jadx_src/com.android.provision.os1.withres/sources/com/android/provision/**` was enumerated (bundled
library code under `androidx/`, `miuix/`, `com/google/protobuf/` etc. inside the same dex was excluded — that is
third-party boilerplate, not Provision's own logic, consistent with how sections 11/15 already scoped "Provision's
own code"). Calls whose target is Provision's own `ProvisionProvider`/`Settings.Secure|Global|System` (the stock
Android settings provider, `com.android.providers.settings`, read/written by essentially every app on the system
and already treated as "generic system plumbing, not a vendor-specific target" by section 8's own classification
convention) are listed once, grouped, rather than row-by-row, since they are not a vendor/anti-rollback/version
check target and there are 60+ of them.

**Calls during/immediately after the language → region (`LocalePicker`) → zone → input-method sequence — highest
priority, per this task's instructions:**

| Call site (file:line) | Mechanism | Target package/component | Data/extras | Notes |
|---|---|---|---|---|
| `fragment/LocalePickerFragment.java:313` (`MiuiInit.initCustEnvironment`, traced fully in §12.1/§13.4) | Binder (AIDL, not a `ContentResolver`/`Intent` call, listed for completeness since it is the one real region-check IPC Provision makes here) | `system_server`'s `MiuiInitServer` (`com.miui.server`, in-process framework service, not a separate installed package) | selected locale string + `IMiuiInitObserver` callback | Already fully traced in §12/§13.4: result (`z`/region-exists-on-this-firmware boolean) is received but never read by the callback. Unchanged by this update. |
| `fragment/LocalePickerFragment.java:350` | `sendBroadcastAsUser` | implicit `android.intent.action.TIMEZONE_CHANGED`, `UserHandle.ALL` | `time-zone` extra | Standard AOSP system broadcast (every app registering for `TIMEZONE_CHANGED` receives it — not vendor-specific; checked against every already-decompiled package's manifest below, §16.4). |
| `fragment/LanguagePickerFragment.java:477` | `sendBroadcastAsUser` | implicit `android.intent.action.TIMEZONE_CHANGED`, `UserHandle.ALL` | `time-zone` extra | Same AOSP system broadcast, fired from the language-picker step instead (whichever of Language/Locale picker finishes last). |
| `activities/DefaultActivity.java` **state-machine transition** `InputMethodState → VersionCheckState` (`DefaultActivity.java:1606-1609`, quoted in full in §16.2) | **In-process `Activity` transition inside Provision's own state machine — not a cross-package IPC call of any kind** | `com.android.provision.activities.VersionCheckActivity` (Provision's own package) | none (no Intent extras; the state machine's `startActivityForResult` carries only the generic Wizard-Manager-style bundle every state transition carries) | **This is the actual trigger — see §16.2.** Listed here because it occurs in exactly the position this task asked to check with highest priority (right after region/locale selection, via the zone-picker/input-method steps), even though it turns out not to be IPC to another package at all. |

**Calls elsewhere in Provision's flow — lower priority, listed per this task's instructions:**

| Call site (file:line) | Mechanism | Target package/component | Data/extras |
|---|---|---|---|
| `DefaultActivity.java:157` | `sendBroadcastAsUser` | implicit `android.provision.action.PROVISION_START` (declared `<protected-broadcast>` by Provision itself) | none |
| `DefaultActivity.java:347` / `global/OemPostActivity.java:96` | `sendBroadcastAsUser` | implicit `android.provision.action.PROVISION_COMPLETE` | none |
| `DefaultActivity.java:1064` / `global/MultiSimSettingsState.java:25` | `sendBroadcastAsUser` | implicit `com.miui.action.SIM_DETECTION` | none |
| `fragment/TermsFragment.java:69` | `sendBroadcastAsUser` | implicit `com.miui.clause_agreed` | none |
| `EnableAccessibilityController.java:63-66` | `sendBroadcast` | **explicit** `ComponentName("com.android.settings", "com.android.settings.MiuiSettingsReceiver")`, action `miui.intent.action.START_TALKBACK` | none |
| `utils/AuraMediator.java:62` | `sendBroadcast` | AOSP DPC-completion-style intent internal to the Aura/enterprise-setup helper flow; not vendor-mismatch-related | n/a |
| `fragment/CongratulationFragment.java:219` | `ContentResolver.call` | `content://com.miui.cotaservice.provisioned_settings` → package **`com.miui.cotaservice`** (OTA/"system update" service) | method `provisionComplete` |
| `fragment/CongratulationFragment.java:321` / `utils/ShortcutProviderUtils.java:63` | `ContentResolver.call` | `content://com.miui.home.launcher.settings`, `content://com.miui.home.app.hide` → package **`com.miui.home`** (launcher) | `setScreenCellCount` / `hideApp`\`restoreHiddenApp` |
| `HomeSearchBarHelper.java:14,65` | `ContentResolver.call` | `content://com.miui.home.launcher.settings/settings` → package **`com.miui.home`** | `android.provider.Settings.System.putString` |
| `fragment/FontSettingsFragment.java:292` / `utils/FontSettingsUtils.java:30` | `ContentResolver.call` | `content://com.android.thememanager.theme_provider` → package **`com.android.thememanager`** | `getFonts` / `applyFont` |
| `utils/MiuiDockUtils.java:17,28` | `ContentResolver.call` | `content://com.miui.securitycenter.remoteprovider` → package **`com.miui.securitycenter`** | `getFeatureStatus`/`is_miui_dock_support` |
| `utils/CarouselUtils.java:184-193` | `ContentResolver.acquireUnstableContentProviderClient`+`.call` | ad-carousel content provider (resolved from a server-fetched carousel config URI at runtime; not a fixed Xiaomi package at compile time) | carousel-specific |
| `Utils.java:566-569` (`getTrustonicSetupIntent`) | `startActivityForResult` with **explicit `setPackage`** | **`com.trustonic.telecoms.setup`** | Wizard-Manager-style bundle |
| `fragment/InputMethodFragment.java:294`, `fragment/OtherSettingsFragment.java:344,511,530,548` etc. | `startActivityAsUser` | implicit `android.intent.action.VIEW`-style license/IME-settings intents (resolved by the platform to whatever handles them; not a single fixed package) | n/a |
| `TimeReceiver.java:18` | `startActivityAsUser` | Provision's own `activities.*` (self-package) | n/a |
| `DefaultActivity.StateMachine.init()` — the rest of the **explicit cross-package `State`s wired into the OOBE flow**, `DefaultActivity.java:1563-1593` | `startActivityForResult` (via `State.transitTo()`/`global/State.java:72`) with explicit `ComponentName` | **`com.xiaomi.ep`** (`MiEpActivationProvisionActivity`, enterprise activation) · **`com.android.updater`** (`ActivationActivity`) · **`com.miui.cloudservice`** (`ActivateDeviceActivity`, `ProvisionSettingActivity`, `FindDeviceSettingsActivity`) · **`com.miui.cloudbackup`** (`ProvisionRestoreActivity`) · **`com.android.thememanager`** (`ThemeProvisionActivity`) · **`com.miui.home`** (`GestureTutorialProvisionActivity`) · **`com.miui.huanji`** (`ProvisionCTAActivity`) · **`com.android.settings`** (`WifiProvisionSettingsActivity` — this is the state immediately *after* `VersionCheckState`, reached only if the version check is bypassed/dismissed, see §16.2) | none beyond the standard Wizard-Manager bundle |

**None of these cross-package targets carries the mismatch strings or a region-comparison read that pairs with
them.** `com.android.settings`, `com.android.thememanager`, `com.miui.home`, `com.miui.cloudservice`, `com.android.updater`,
`com.trustonic.telecoms.setup`, `com.miui.cotaservice`, `com.miui.securitycenter`, `com.xiaomi.ep`, `com.miui.cloudbackup`,
`com.miui.huanji` are **not** decompiled in this repo at either firmware generation; none was queued for pulling by
this update, for the reason given in §16.2/§16.4 below — the trigger did not require it.

### 16.2 The actual trigger: `DefaultActivity`'s state machine inserts `VersionCheckActivity` — Provision's own, previously-undiscovered second activity that *does* read `R.string.software_version_mismatch`

**`VersionCheckActivity` and `VersionCheckFragment` exist in `com.android.provision` on OS1.0.2.0 and do not exist
at all on OS3.0.303.0** — confirmed by a directory-wide search for `VersionCheck` across
`jadx_src/com.android.provision.withres/` (zero matches, any file) versus
`cmp_os1/jadx_src/com.android.provision.os1.withres/` (present, both `.java` files plus the manifest entry and the
layout XML). Section 11's own full 28-activity inventory of the OS3 manifest (quoted in that section) does not
include it either. **This single class was never looked at by sections 1-15**, because every prior session's
searches were keyed on the exact screenshot *string* (found dead in both builds' `R.java`/`strings.xml`) or on
`SystemServerImpl` (a completely different file/mechanism) — nobody had yet enumerated Provision's *own* activity
list specifically for the OS1 build and asked "does any of these call sites in this list reference the resource
sections 2-4 called dead."

**`VersionCheckActivity.onCreate()`**
(`cmp_os1/jadx_src/com.android.provision.os1.withres/sources/com/android/provision/activities/VersionCheckActivity.java:21-37`,
copied verbatim to `cmp_os1/section16_evidence/VersionCheckActivity.java`):
```java
public void onCreate(Bundle bundle) {
    super.onCreate(bundle);
    getSupportFragmentManager().beginTransaction().replace(R$id.provision_container, VersionCheckFragment.newInstance()).commit();
    getSupportFragmentManager().executePendingTransactions();
    Resources resources = getResources();
    int i = R$string.software_version_mismatch;
    setTitle(resources.getString(i));
    setPreviewView(getDrawable(R$drawable.check_version));
    ImageView imageView = (ImageView) findViewById(R$id.provision_preview_img);
    imageView.setContentDescription(getResources().getString(i));
    ...
}
```
**This is a live, direct `R.string.software_version_mismatch` read, used as the screen's own title** — the exact
resource sections 2-4/13.2 proved compiled-but-uncalled in *every* decompile checked up to this point. The body
text comes from the layout XML itself, not Java code, which is why the earlier `getIdentifier()`/literal-ID sweeps
(§3, §12.3) never found it: `res/layout/version_check_provision.xml`
(`cmp_os1/jadx_src/com.android.provision.os1.withres/resources/res/layout/version_check_provision.xml:21`, copied
to `cmp_os1/section16_evidence/version_check_provision.xml`):
```xml
<TextView
    ...
    android:text="@string/software_version_mismatch_summary"
    .../>
```
`software_version_mismatch_summary` is, verbatim, the Chinese body text the owner reported:
`该设备与软件版本不匹配，有不可知风险，请联系经销商解决。` (section 2's quote of this exact string, confirmed byte-identical in
OS1 by section 13.2). The button: `VersionCheckFragment.onViewCreated()`
(`cmp_os1/jadx_src/com.android.provision.os1.withres/sources/com/android/provision/fragment/VersionCheckFragment.java:35-48`,
copied to `cmp_os1/section16_evidence/VersionCheckFragment.java`) relabels the wizard's own "Next" button to
`R$string.shut_down` (关机 = "shut down") and wires it, and the generic preview-image click, to:
```java
private void shutDown() {
    Intent intent = new Intent("com.android.internal.intent.action.REQUEST_SHUTDOWN");
    intent.putExtra("android.intent.extra.KEY_CONFIRM", false);
    Utils.startActivityAsUser(getContext(), intent);
}
```
— matching the owner's exact description of the screen's only two buttons (the wizard framework's own standard
"Back" button, which this Activity never disables since it has no `hasNavigationButton()`/`onBackPressed()`
override anywhere in its own two files, plus this relabeled "shut down" button) **verbatim: "返回/关机" (back/shut
down).**

**When this Activity is reached — the exact state-machine wiring, quoted in full
(`cmp_os1/jadx_src/com.android.provision.os1.withres/sources/com/android/provision/activities/DefaultActivity.java:1554-1618`,
full excerpt saved to `cmp_os1/section16_evidence/DefaultActivity_VersionCheck_excerpt.txt`):**
```java
State stateCreate = State.create("StartupState");
State targetClass = State.create("LanguageState").setTargetClass(LanguagePickerActivity.class);
State targetClass2 = State.create("ZonePickerState").setTargetClass(ZonePickerActivity.class);
State targetClass3 = State.create("InputMethodState").setTargetClass(InputMethodActivity.class);
...
State targetClass14 = State.create("LocalePickerState").setTargetClass(LocalePickerActivity.class);
State targetClass15 = State.create("VersionCheckState").setTargetClass(VersionCheckActivity.class);
...
setNextState(targetClass, targetClass14);        // LanguageState    -> LocalePickerState  (region picker)
setNextState(targetClass14, targetClass2);       // LocalePickerState -> ZonePickerState
setNextState(targetClass2, targetClass3);        // ZonePickerState   -> InputMethodState
...
} else if (Utils.isNewGlobalOOBE()) {
    if (Utils.checkVersionConsistent() && Utils.VERSION_CHECK_TAG != 1) {
        setNextState(targetClass3, targetClass15);   // InputMethodState -> VersionCheckState
        ...
    } else {
        setNextState(targetClass3, targetClass10);   // -> TermsState (normal path)
    }
}
```
The flow is: Language → **LocalePicker (region selection)** → ZonePicker → InputMethod → **VersionCheckState**,
exactly matching the owner's reported sequence (welcome → language → region → block), with Zone/InputMethod being
ordinary intermediate steps whose own `isAvailable()` gates can skip them without visible UI on many configs — so
the owner's perception of "right after region selection" is architecturally consistent with this wiring whether or
not those two intermediate screens were separately visible.

**The exact condition, both halves read directly, both already-known to this report:**
- `Utils.checkVersionConsistent()` (`Utils.java:286-288`): `SystemProperties.get("ro.boot.hwc","").equals("CN") &&
  Build.IS_INTERNATIONAL_BUILD` — **CN-fused hardware (`ro.boot.hwc`, a `ro.boot.*` cmdline-sourced, per-unit,
  hardware-side property per §12.6's own classification) running an International/Global-flavored firmware
  (`Build.IS_INTERNATIONAL_BUILD`, software/firmware-side per the same table)** — structurally the same
  *category* of condition (hardware region vs. firmware region) as section 8's OS3-only `isLockRegion()`/WATU
  check, but a different, independently-coded implementation, reading a different hardware property
  (`ro.boot.hwc` rather than `ro.boot.lock_region`) and living inside Provision.apk's own Activity/state-machine
  layer rather than inside `system_server`.
- `Utils.VERSION_CHECK_TAG != 1`: the one-time exemption. Set to `1` only when
  `MisysUtils.MisyReadFile("/mnt/vendor/persist/stability/", <power-record filename>)` on this unit's own
  `vendor/persist` partition literally equals the string `"parallel_import_properties"` (`DefaultActivity.java:149-151`)
  — a vendor-`persist`-partition marker this report has not previously encountered, used to whitelist officially
  recognized "parallel import" (grey-market-but-authorized) CN-hardware-running-Global-firmware units. **This file
  is per-unit persistent storage, not part of the `system`/`vendor`/`product`/`system_ext` images this project's
  work reads/re-signs**, and it is absent by default (the check only sets the tag, never creates the file).

**This fully and directly explains the owner's real-device observation, with executable code, not inference:**
on the owner's actual CN-region-hardware test unit (so `ro.boot.hwc=="CN"`), flashed with this
`flame_in_global_images_..._in_...tgz` build (an International/Global-flavored image, so
`Build.IS_INTERNATIONAL_BUILD` is true), with no parallel-import marker file on this unit's `vendor/persist`
partition (the default state for a unit that wasn't specifically provisioned as an authorized parallel-import
device), `checkVersionConsistent()` evaluates `true` and `VERSION_CHECK_TAG` stays `0` — so the state machine
inserts `VersionCheckActivity` immediately after the input-method step, which titles itself
"软件版本不匹配"/"Unsupported software" (`R.string.software_version_mismatch`), bodies itself with the owner's exact
reported Chinese text (`R.string.software_version_mismatch_summary`), and offers only "返回" (the wizard's standard
back button, never disabled here) and "关机" (this Activity's own relabeled shutdown button) — **inside the live,
already-booted `com.android.provision` process**, which also explains the owner's separately-observed ANR/
auto-restart behavior from rapid-tapping (section 12's framing): the process never left, never rebooted into
recovery, and never called out to any other package to paint this screen. It is Provision showing its own,
never-before-enumerated second screen, to itself, from its own state machine.

### 16.3 Resolution of the owner's cross-package hypothesis, stated precisely

Neither half of the hypothesis this task was built on turns out to be correct, but the investigation it demanded —
building the complete outbound-IPC picture — is exactly what surfaced the real answer:
- **"Provision launches some other, never-investigated app"** — not the mechanism. The state-machine transition
  that matters (`InputMethodState → VersionCheckState`) targets `com.android.provision.activities.VersionCheckActivity`,
  Provision's own package, not an external app. The actually-reached *external* app states in the same state
  machine (`com.xiaomi.ep`, `com.android.updater`, `com.miui.cloudservice`, `com.miui.cloudbackup`,
  `com.android.thememanager`, `com.miui.home`, `com.miui.huanji`, `com.android.settings`) all come either earlier
  or later in the wiring and, per §16.1, none of their call sites carries mismatch/region-comparison data.
- **"Some other app launches/monitors Provision"** — also not the mechanism, and separately checked: no
  already-decompiled package (80+ in `jadx_src/`, re-checked here plus the two OS1-specific jars in `cmp_os1/jadx_src/`)
  declares a `<receiver>` or registers for `miui.intent.action.MIUI_REGION_CHANGED` or
  `miui.intent.action.MIUI_INIT_COMPLETED` anywhere — confirmed by a fresh search of every `.java`/`.xml` file in
  both trees (§16.4 below); `MiuiInitServer.java:127-128` in `miui-services.jar` is still the **only** sender of
  either broadcast, exactly as section 12 already found, and it still has zero listeners anywhere this project has
  decompiled.
- **What the hypothesis correctly anticipated:** that the check lived in a component "never individually
  investigated" — true in spirit, just not in the cross-package sense assumed. `VersionCheckActivity` had never
  been individually investigated because no prior section's search strategy (string search, resource-ID search,
  `SystemServerImpl`-focused trace, `mmscan` byte sweep, methodology audit) was built to read Provision's own
  *activity inventory* for the OS1 build and connect it back to the already-known-dead resource names. It took
  building the full outbound-call enumeration this task asked for to notice it.

### 16.4 Reverse direction, checked as asked: no receiver for `MIUI_REGION_CHANGED`/`MIUI_INIT_COMPLETED` anywhere, and no already-decompiled package's manifest references `com.android.provision`

A fresh, repo-wide search (not reused from section 12, re-run specifically for this update) for the literal
strings `miui.intent.action.MIUI_REGION_CHANGED` and `miui.intent.action.MIUI_INIT_COMPLETED` across every `.java`
and `.xml` file in `jadx_src/` (80+ already-decompiled OS3-era packages) and `cmp_os1/jadx_src/` (the two
OS1-specific pulls) returns exactly two hits, both senders, both already known:
```
miui-services.os1/sources/com/miui/server/MiuiInitServer.java:127: sendBroadcast(new Intent("miui.intent.action.MIUI_INIT_COMPLETED"), "miui.os.permisson.INIT_MIUI_ENVIRONMENT")
miui-services.os1/sources/com/miui/server/MiuiInitServer.java:128: new Intent("miui.intent.action.MIUI_REGION_CHANGED")
```
**Zero receivers, in any `<receiver>`/`<intent-filter>` manifest entry or any `registerReceiver()` call, anywhere
in either decompile tree, for either action.** This does not newly implicate anything (consistent with section
12's narrower check of the same two actions), and it is now moot for explaining the owner's screen since §16.2
found the real mechanism needs no broadcast listener at all — but it closes out this task's explicit request to
check the reverse direction.

Separately, a manifest-wide grep of every already-decompiled package's `AndroidManifest.xml` (`jadx_src/*/resources/AndroidManifest.xml`,
`cmp_os1/jadx_src/*/resources/AndroidManifest.xml`) for the literal string `com.android.provision` finds only
Provision's own two manifests (self-references) and the already-known, unrelated `ProvisionResourceOverlay.apk`
(`targetPackage="com.android.provision"`, section 15.3, a resource-only brand-logo overlay with no code, already
fully enumerated and cleared) — **no other package's manifest names, targets, or declares an intent-filter for
`com.android.provision` or any of its components, on either firmware build.** No BOOT_COMPLETED/
PRE_BOOT_COMPLETED/ACTION_USER_UNLOCKED receiver anywhere in either tree references Provision by name or
component either (checked by the same grep pass); the handful of such receivers that do exist belong to unrelated
packages' own first-boot setup tasks (already catalogued by this project's broader `action_list.json` work, section
11 step 4) and none was newly flagged as provision-adjacent by this pass.

### 16.5 Overall verdict (supersedes section 15 / the report's long-standing "(c) INCONCLUSIVE")

**(a) — CONFIRMED, with exact code, for the actual firmware build and device state the owner is running.**

- **The trigger:** `com.android.provision.activities.DefaultActivity`'s own `StateMachine.init()` inserts
  `VersionCheckActivity` immediately after the OOBE input-method step whenever `Utils.checkVersionConsistent()`
  (`ro.boot.hwc=="CN"` hardware fuse + `Build.IS_INTERNATIONAL_BUILD` firmware flag both true) is true and
  `Utils.VERSION_CHECK_TAG` was not set to `1` by a `parallel_import_properties` marker on the unit's own
  `vendor/persist` partition. `VersionCheckActivity` titles itself with `R.string.software_version_mismatch` and
  bodies itself (via its layout XML) with `R.string.software_version_mismatch_summary` — the owner's exact reported
  title and body text, byte-identical, confirmed present and now confirmed **live, not dead**, specifically on
  **OS1.0.2.0** (this class and its wiring do not exist on OS3.0.303.0 at all — Xiaomi evidently replaced this
  Provision-hosted, hardware-vs-firmware check with the `system_server`-hosted `isLockRegion()`/WATU mechanism
  found in section 8 at some point between these two builds, consistent with section 13.3's already-documented,
  independently-discovered "OS1 doesn't have WATU yet" finding — this update identifies what OS1 has *instead*).
- **No cross-package call produces this screen; no other package needs to be pulled to explain it.** The complete
  outbound-IPC enumeration (§16.1) and the reverse-direction receiver/manifest sweep (§16.4) both come back clean
  of any vendor-specific mismatch-adjacent target — the screen is entirely intra-process, intra-APK.
- **Consistent with every piece of real-device evidence the owner has reported across sections 8-13:** post-boot
  (not bootloader-level — confirmed, this fires from a live, already-running `Activity`), inside the visible OOBE
  flow right after region selection (confirmed, exact state-machine position), inside the live
  `com.android.provision` process (confirmed, explaining the ANR/auto-restart-by-rapid-tapping behavior), with
  only "返回"/"关机" buttons (confirmed, exact button wiring), on an **unlocked bootloader** (confirmed — this
  check has no `ro.secureboot.lockstate` gate anywhere in its path, unlike the *other two* checks inside OS1's
  `SystemServerImpl.enforceVersionPolicy()` per section 13.3), on a **network-disconnected** device (confirmed —
  every value read, `ro.boot.hwc`, `Build.IS_INTERNATIONAL_BUILD`, and the local `vendor/persist` marker file, is
  fully local/static, no network dependency anywhere in this path), on **confirmed-correct firmware**
  (consistent — the mechanism is not "wrong file flashed," it is "this specific hardware/firmware region
  combination is one `checkVersionConsistent()` is designed to flag, regardless of whether the image itself is
  intact and legitimate").
- **This closes the report's long-standing residual gap.** Sections 10-15's "the owner's account has no
  corresponding code path in either `com.android.provision` or `miui-services.jar`" is **superseded**: a
  corresponding code path exists, was simply never enumerated until this update built the full outbound-call table
  the owner's hypothesis called for and read `DefaultActivity`'s complete state-machine wiring (not just the
  locale-picker-adjacent slice sections 12-13 already covered) specifically for the OS1.0.2.0 build.

### 16.6 Housekeeping

Per this task's scope: nothing under `apks_out/`, `jadx_src/`, `bundle/`, `out/`, `cmp_os1/apks_out_os1/`,
`cmp_os1/bundle_os1/`, `cmp_os1/jadx_src/`, or any other previously-committed artifact was modified. No new
firmware pull, CI dispatch, or scratch branch was needed for this update (unlike sections 13-15) — every file
examined was already present in this project's existing `cmp_os1/jadx_src/`/`jadx_src/` decompiles from prior
sessions. This update's only new material is this report section plus four small, non-binary evidence files under
`cmp_os1/section16_evidence/` (`VersionCheckActivity.java`, `VersionCheckFragment.java`,
`version_check_provision.xml`, and `DefaultActivity_VersionCheck_excerpt.txt` — a short hand-picked excerpt of the
relevant lines from the much larger `DefaultActivity.java`, not the whole file), matching this repo's "CI scripts
and recipes only, no firmware stored in this repository" rule and the existing `cmp_os1/section15_evidence/`
precedent.

## 17. Follow-up: tracing the actual source of `ro.boot.hwc` (and re-examining `ro.boot.lock_region` the same way)

**Trigger:** the owner explicitly challenged section 16's (and sections 8-10's) classification of `ro.boot.hwc`
and `ro.boot.lock_region` as "hardware-fused," on the grounds that this repo only ever argued it from the
`ro.boot.*` *naming convention*, never from direct evidence of what physically backs the value (a QFPROM/eFuse
register vs. a writable NV/persist/devinfo-partition value vs. a bootloader-build-time constant that varies by
SKU). This section traces the question as far as this repo's own extracted artifacts (plus public community
reporting, clearly marked as such) actually go, and is explicit about where the trail runs out.

### 17.1 The general AOSP mechanism — confirmed, from first principles plus this repo's own evidence

This part is well-documented AOSP behavior, not something this project needed to reverse-engineer from scratch,
but it is worth stating precisely and then checking it against what this repo actually contains:

- `init` (the PID-1 native process, not part of any decompiled Java/dex this project works with) populates
  `ro.boot.*` properties **directly from the kernel command line and the kernel bootconfig** during early-init
  property loading (`property_service.cpp` / `init.cpp`'s `property_load_boot_defaults()` in upstream AOSP). Every
  `androidboot.X=Y` token on the assembled kernel cmdline (or bootconfig) becomes `ro.boot.X=Y`. There is **no
  init.rc line, no Java/framework code, and no app** that sets a `ro.boot.*` property — it is populated once,
  before `zygote`/`system_server` even starts, and being `ro.*` it is then immutable for the life of the boot
  (barring root-level property-area tampering, see §17.5).
- Consequence: whoever **assembles the final kernel command line/bootconfig** — on this device, the Qualcomm-derived
  bootloader chain (PBL → XBL → **ABL**, which hands off to the Linux kernel) — is the only thing that actually
  *sources* `androidboot.hwc`. By the time `system`/`vendor`/`product`/`system_ext` code runs, the value is already
  fixed; nothing in those partitions can write it, only read it.
- **Checked directly in this repo's own artifacts, not just asserted:**
  - Every one of the ~15 `SystemProperties.get("ro.boot.hwc", ...)` call sites found across both firmware
    generations (`Utils.java`, `SystemServerImpl.java`, `PowerFingerprintServiceStubImpl.java`,
    `GnssLocationProviderImpl.java`, `BaseMiuiPhoneWindowManager.java`, `SLAAppLib.java` — listed in full in §17.2
    below) is a **read**. A repo-wide search for any `SystemProperties.set("ro.boot.hwc"` or any init .rc
    `setprop ro.boot.hwc` returns **zero matches** anywhere in `bundle/tree/**`, `cmp_os1/bundle_os1/tree/**`, or
    any decompiled `jadx_src`/`cmp_os1/jadx_src` source tree.
  - `bundle/tree/odm/etc/device_sar_config.xml` and `cmp_os1/bundle_os1/tree/odm/etc/device_sar_config.xml`
    (identical on both firmware generations) list `<prop prop_name="ro.boot.hwc">CN</prop>` /
    `India` / `default` inside `<deviceSarConfig>` blocks — this is a **consumer**, not a source: it is the SAR
    (radiation-exposure antenna power table) subsystem selecting which config block applies by matching the
    *already-set* property value, exactly like every other `SystemProperties.get` call site.
  - `bundle/tree/mi_ext/product/etc/cust_features/cust_features.xml:104` lists `ro.boot.hwc` inside an
    `mbn_feature_info` array (alongside `ro.vendor.radio.build_region`, `persist.radio.mbn_hw_sub0`, etc.) — again
    a **consumer list** (radio/MBN feature-matrix keys to read), not a definition.
  - `system_ext_property_contexts:112` (both firmware generations) labels `ro.boot.hwc` as
    `u:object_r:exported_default_prop:s0`. This is only an SELinux access-control label for the property area and
    is the default label applied to **any** property not explicitly listed elsewhere (including arbitrary
    `ro.boot.*` properties under the general AOSP convention) — it says nothing about where the value's bits
    physically come from, and does not indicate it is writable by anything in `system_ext`.
  - `bundle/tree/system/system/etc/init/kcmdlinectrl.rc` is the only system-partition `.rc` file this repo found
    that reacts to `kcmdline.*` properties at all, and it manages an unrelated property (`kcmdline.binder`) via a
    separate `kcmdlinectrl` binary — it does **not** touch `ro.boot.hwc` and provides no general override path for
    any `ro.boot.*` property.
  - **Gap, stated plainly:** `init`'s own native source (`property_service.cpp`) is not part of this project's
    decompiles (it is not a Java/dex component; nothing in `jadx_src`/`cmp_os1/jadx_src` covers it) and was not
    independently disassembled here. The claim above rests on (a) the universally-documented AOSP mechanism
    (external, not this-repo knowledge) and (b) this repo's own exhaustive absence-of-a-setter search, not on a
    direct read of this device's own `init` binary.

**Conclusion for §17.1: confirmed as far as this repo's evidence goes** — no `system`/`vendor`/`product`/
`system_ext` file sets `ro.boot.hwc`; every hit is a read. Combined with the well-known AOSP `init` mechanism, the
value is populated once, pre-boot, by the bootloader-assembled cmdline/bootconfig.

### 17.2 Searching this project's boot-chain artifacts for the literal cmdline/bootconfig string — partial coverage, one real gap found

- **`bundle_boot/boot_header.txt`** (`fastboot`/`unpack_bootimg`-style header dump of `boot.img`): the boot image's
  own `--cmdline` field is **the empty string** (`--cmdline ''`). No `androidboot.*` tokens live here at all on
  this header-version-4 image — expected for a modern (Android 12+ GKI-style) split boot/vendor_boot layout, where
  `boot.img` carries only the generic kernel and an empty/placeholder cmdline.
- **`bundle_boot/vendor_boot_header.txt`**: `vendor_boot`'s own `--vendor_cmdline` field is:
  `video=vfb:640x400,bpp=32,memsize=3072000 nokaslr log_buf_len=2M mtdoops.fingerprint=... swinfo.fingerprint=... bootconfig`.
  **No `androidboot.hwc` (or any `androidboot.*` token at all) appears in this string.** It ends in the literal
  word `bootconfig`, which is the Android 12+ convention signaling that the real `androidboot.*` parameter set is
  carried in a **separate vendor bootconfig trailer**, not in this cmdline string.
- The header also declares `--vendor_bootconfig bi_vendor_boot/bootconfig`, and the original CI unpack run (whose
  text log is still present) did extract that file: `bundle_boot/vendor_boot_parts.txt` /
  `bundle_boot/log.txt` both list it — `-rw-r--r-- 1 runner runner 153 ... bootconfig`.
  **However, the binary `bootconfig` file itself (153 bytes) is not actually present on disk in this workspace
  today** (`bundle_boot/vendor_boot/` only contains the `vendor_ramdisk00/`/`vendor_ramdisk01/` subfolders that
  were selectively copied out; the top-level `bootconfig`/`dtb`/`kernel` blobs the original CI job listed were not
  retained — consistent with `bundle_boot/` being `.gitignore`d entirely and this being a disk-space-limited,
  selective extraction, not a full archival unpack). The same applies to `dtb` (3.8 MB, also listed but not
  present) — on this Qualcomm platform the final assembled cmdline is often also mirrored into the device tree's
  `/chosen/bootargs` node by ABL, and that path is equally unavailable here.
  **This is a genuine, stated gap: the literal `androidboot.hwc=...` token (if it is even present verbatim in the
  cmdline/bootconfig at all, as opposed to being injected into the DTB chosen node, or constructed by ABL from a
  read it does at runtime) cannot be confirmed or refuted from any artifact currently on disk in this repo.** It
  is plausible this never makes it into any image-resident, statically-created cmdline string at all — if ABL
  reads an eFuse row or a devinfo-partition field *at boot time* and injects `androidboot.hwc=<value>` into the
  cmdline it hands to the kernel on the fly, there would be no static copy of the string to find in any firmware
  image at rest to begin with; it only exists transiently at runtime inside ABL's own memory.
- **Bootloader/firmware-partition binaries (`abl.elf`, `xbl.melf`/`xbl_config.elf`, `aop.mbn`, etc.):** checked
  `bundle/fw/*.txt` and `cmp_os1/bundle_os1/fw/*.txt` (the only artifacts this project has for these partitions).
  Every one of these is a **size/version-string metadata stub only** — e.g. `abl.elf.txt` contains exactly
  `# abl.elf  size=241464` and nothing else; `aop.mbn.txt` contains four `IMAGE_*_STRING=`/`QC_IMAGE_VERSION_STRING=`
  build-provenance lines and nothing else. **No full `strings` pass (or any other content extraction) was ever run
  against any bootloader-partition binary in this project** — `binstr_out/` (the one folder that *does* hold a
  real `strings` dump + `file`-type pass) only covers `system`/`vendor`/`product`/`system_ext`/`odm` binaries
  (`odm_bin_*`, `system_ext_bin_*`, `vendor_bin_*`, etc. — see `binstr_out/s/`), never `abl`/`xbl`/`aop` or any
  other firmware-partition image. **Stated plainly: this project has never looked for the literal string `hwc`,
  `androidboot.hwc`, `QFPROM`, `efuse`, `oem_config`, `devinfo`, or `oem_id` inside the actual bootloader binary
  content, because that content was never extracted in the first place.** This is the single largest evidentiary
  gap for this question and this report does not paper over it.

### 17.3 The `devinfo` partition — never dumped; a stated gap, not an assumption

`devinfo` appears in exactly three places in this repo, all partition-table metadata, never partition content:
- `bundle/pkg/getvar-all.txt:69-70` — `fastboot getvar all` output: `partition-type:devinfo:raw`,
  `partition-size:devinfo: 0x2000` (8 KiB).
- `bundle/pkg/partition_ext.xml:135` and `bundle/pkg/rawprogram4.xml:62` — GPT/EDL flashing metadata (label,
  type GUID, physical offset, size) used by Xiaomi's own flashing tool, not partition contents.
- `analysis/PLAN_SIGNING.csv`/`PLAN_TIERS.csv`/`ledger_merged.csv` — this project's own tiering notes classify
  `devinfo` (alongside `apdp`, `persist`, `modemst1/2`, `keystore`, `secdata`, etc.) under **"security-keep,
  EDL-only, never"** — i.e., a partition this project has deliberately never touched or dumped, by design, because
  it is treated as a per-unit/security-sensitive partition.
**No dump or extraction of `devinfo`'s actual 8 KiB content exists anywhere in this project, at any session.**
This is stated here as a plain gap, not fabricated: if `ro.boot.hwc` (or the data ABL reads to decide it) in fact
lives inside this 8 KiB `devinfo` partition — which would make it a **writable NV/partition value**, not a fused
register, even though it would still be outside every partition this project's repack touches — this repo has no
way to confirm or refute that today. Dumping it would require EDL/fastboot access to the physical device, which is
out of scope for a decompile-and-repack project and was correctly never attempted.

### 17.4 This project's own decompiled MIUI/AOSP sources — no `Hwc`/`HardwareConfig` class, no comment revealing the data source, but one naming clue

- A repo-wide filename search for `Hwc`/`HardwareConfig` returns only `HardwareConfigState.java`
  (`com.bumptech.glide`'s GPU/bitmap-config helper, inside `com.android.camera`'s bundled Glide library) — entirely
  unrelated, a false-positive hit on the substring "Hardware...Config".
- No class named anything like `HwcManager`/`RegionFuse`/`DeviceConfig` in any decompiled `miui-services`/
  `provision`/`settings` source makes a comment, log string, or Javadoc that explains what backs `ro.boot.hwc` or
  spells out "hwc" (most plausibly "**h**ard**w**are **c**ountry", inferred from usage, not confirmed by any
  comment).
- The one genuine clue this repo's own decompiles add: `SystemServerImpl.java:228` names the local variable
  holding `SystemProperties.get("ro.boot.hwc")`'s result `country` (method `isGlobalHaredware()` — sic, Xiaomi's
  own typo for "Hardware"), and `enforceVersionPolicy()`'s gate for the India-hardware check
  (`SystemServerImpl.java:244`) is `"locked".equals(SystemProperties.get("ro.secureboot.lockstate"))` — i.e. Xiaomi
  itself only enforces this check when the **bootloader is locked**, treating `ro.boot.hwc` as a property that is
  trustworthy precisely *because* it is bootloader-sourced and the bootloader's integrity is itself guarded by the
  lock state. This is consistent with (but does not independently prove) a boot-time, pre-Android source; Xiaomi's
  own code evidently relies on the same "cmdline-sourced, can't be forged without also defeating the locked
  bootloader" property this report has been assuming — it just does not say *which* physical register or partition
  backs it.

### 17.5 External corroboration (public community reporting — NOT independently verified against this device, clearly separated from the above)

A web search for `"ro.boot.hwc"` and related terms turns up consistent, independent confirmation of the same
*behavioral* facts this repo found by other means, from the Android modding/custom-ROM community — cited here as
corroboration only, not as a substitute for the repo's own evidence:

- A Qualcomm-device-tree snippet for a different Xiaomi device (`TeamWin/android_device_xiaomi_moonstone`,
  `init/init_moonstone.cpp`) shows AOSP's own `vendor_load_properties()` **reading** `ro.boot.hwc` (via
  `GetProperty`, already-set by the time this native `init` hook runs) to decide a cosmetic model-name override —
  this is independent, device-tree-level confirmation that `ro.boot.hwc` is available to `init` as an
  already-populated read-only value, consistent with §17.1, but it is a different Xiaomi SoC/device family than
  `flame`, not this project's own hardware [github.com/TeamWin/android_device_xiaomi_moonstone, issue #1].
- Multiple Magisk-module issue threads (`kdrag0n/safetynet-fix` #184, #224) show users on real Xiaomi/Redmi
  hardware needing a **root-level runtime override** (`resetprop`-style `maybe_set_prop ro.boot.hwc CN GLOBAL`) to
  mask the property *after* flashing a different-region ROM — and explicitly warn that mismatching it can
  **bootloop** the device. This is meaningful corroboration of the practical point that matters most for this
  project: **flashing a different firmware package onto the same hardware does not, by itself, change
  `ro.boot.hwc`** — it takes a dedicated root tool operating outside normal Android property rules to fake it,
  which would not be necessary if `system`/`vendor`/`product` content could set or change it directly
  [github.com/kdrag0n/safetynet-fix, issues #184 and #224].
- The same `moonstone` issue thread notes that *the same underlying hardware* (`sunstone`) ships with `hwc` values
  of `CN`, `GL`, **or** `IN`/`INDIA` depending on which regional unit it is — i.e., `hwc` is a per-unit/per-SKU
  value baked in at the factory for that specific sales unit, not a single constant shared by all units of a given
  chip/hardware design. This is consistent with either a per-unit eFuse write at manufacturing time **or** a
  per-SKU bootloader/devinfo value flashed at the factory — it does not, on its own, distinguish between those two
  (both are set once at the factory and are not touched by reflashing the OS partitions later).
- No source found in this web search (nor any found by the general terms `Xiaomi "hwc" property region` /
  `QFPROM`/`efuse` + `hwc`) states, with any technical citation, that `ro.boot.hwc` is backed by a specific QFPROM/
  eFuse row, nor does any source show Xiaomi/Qualcomm documentation naming its concrete data source. The public
  modding community's knowledge, like this repo's own evidence, stops at "it's a read-only, bootloader-sourced,
  per-unit property that requires root tooling to override" — it does not resolve eFuse-vs-partition-vs-bootloader-
  constant either.

### 17.6 `ro.boot.lock_region` re-examined the same way — same conclusion, same gap

Repeating the exercise for `ro.boot.lock_region` (the OS3/`SystemServerImpl.isLockRegion()` mechanism, §8-10):
- Same read-only pattern: every occurrence in this repo (`SystemServerImpl.java` and the scan-tool outputs in
  `ci/region_grep.py`, `ci/lockstate_grep.py`, `ci/mismatch_scan.py`, `mmscan_out/hits.tsv`) is a
  `SystemProperties.get` read; zero `set` sites found anywhere in `system`/`vendor`/`product`/`system_ext` on
  either firmware generation.
- No `system_ext_property_contexts` entry at all for `ro.boot.lock_region` specifically (only the generic
  `ro.boot.hwc` and `ro.boot.product.theme_customize` entries exist in that file) — it simply falls through to the
  same default `exported_default_prop` handling every undeclared `ro.boot.*` property gets, same as §17.1's
  non-finding for `hwc`.
- Same bootloader-artifact gap: no bootconfig/cmdline content, no bootloader-binary strings dump, and no
  `devinfo` dump exist in this repo to show literally where `lock_region`'s value is assembled from, for the exact
  same reasons given in §17.2/§17.3.
- No external web corroboration was specifically sought for `lock_region` (it appears to be a MIUI/Xiaomi-internal
  naming not widely discussed in the public modding community the way `hwc` is); this report does not claim any
  such corroboration exists.
**Conclusion: identical evidentiary status to `ro.boot.hwc` — confirmed read-only and AOSP-`ro.boot.*`-sourced
from this repo's own code; physical origin (eFuse vs. partition vs. bootloader-build constant) is an equally
untraced gap, not a verified fact, for this property too.**

### 17.7 Calibrated final conclusion

| Question | Answer | Confidence basis |
|---|---|---|
| Is `ro.boot.hwc` (and `ro.boot.lock_region`) populated by Android's `init` from the kernel cmdline/bootconfig, with no Android-side/system-image-side setter? | **Yes.** | Confirmed in this repo: exhaustive search of every decompiled source and every `system`/`vendor`/`product`/`system_ext`/`odm` config file finds zero setters, only reads (§17.1, §17.6); corroborated by the universally-documented AOSP `init` mechanism (external knowledge, not repo-specific) and by an independent Xiaomi device-tree snippet showing the same read-only pattern (§17.5). |
| Is the value **literally a QFPROM/eFuse hardware register** (truly fixed in silicon)? | **Genuinely undetermined from available evidence.** Plausible but not confirmed. | No bootloader binary (`abl`/`xbl`/`aop`) was ever strings-dumped in this project (§17.2); no `devinfo` partition dump exists (§17.3); no boot/vendor_boot cmdline or bootconfig content survives in this workspace to show the literal token or any nearby `QFPROM`/`efuse`/`devinfo` string (§17.2); no decompiled Java source names the mechanism (§17.4); no public source found names a concrete physical register either (§17.5). |
| Could it instead be a writable NV/persist/devinfo-partition value, or a bootloader-build-time constant that varies by SKU? | **Also plausible, also not confirmed or excluded.** The `moonstone`/`sunstone` evidence (§17.5) that the *same hardware design* ships with different `hwc` values per regional SKU is consistent with either a per-unit eFuse write or a per-SKU factory-time devinfo/bootloader value — both are set once at manufacturing and neither is reachable by reflashing OS partitions later, so this ambiguity does not change this project's practical conclusion (next row). | Same evidentiary gaps as above; this repo cannot distinguish these two possibilities with what it has extracted. |
| **Does this affect the one thing that actually matters for this project's plan — is `ro.boot.hwc` (and `ro.boot.lock_region`) unaffected by reflashing `system`/`vendor`/`product`/`system_ext`?** | **No — the answer is still yes, regardless of which physical source it turns out to be.** | This follows from the `ro.boot.*`-is-cmdline/bootconfig-only mechanism alone (§17.1), which is confirmed, **not** from the eFuse-vs-partition question, which is not. Whether the bootloader derives the value from a fused register, from `devinfo`, or from a build-time constant baked into the specific ABL/XBL image flashed at the factory, none of those sources lives inside `system`/`vendor`/`product`/`system_ext`, and nothing this project's repack touches can reach any of them. Practically corroborated (not proven) by the public Magisk-module reports (§17.5) showing that flashing a different-region ROM package alone does not change `ro.boot.hwc` — a root-level runtime override tool is needed to fake it, and mismatching it against the real hardware value is reported to bootloop the device. |

**Plain statement of the correction this section makes to sections 8-16 and the 2026-12-28 DECISIONS.md entry:**
"hardware-fused" was an overstatement of what this repo had actually traced — the repo-confirmed fact is narrower
("read-only, bootloader/cmdline-sourced, unaffected by this project's repack") and the literal "fused in an eFuse"
detail was an assumption riding on the `ro.boot.*` naming convention, not a traced finding. That narrower,
repo-confirmed fact is exactly what the project's plan actually depends on, so **no change to section 8-16's
risk assessment or this project's repack plan is required** — but the report's own language should not claim
eFuse-level certainty it never earned, and this section is the correction of that overstatement.

### 17.8 Housekeeping

Per this project's existing convention: no firmware blobs, no binary artifacts, and nothing under `bundle/`,
`jadx_src/`, `apks_out/`, or any previously-committed `cmp_os1/` content was added or modified for this section.
This update's only new material is this report section itself and the short dated follow-up note appended to
`analysis/DECISIONS.md`'s 2026-12-28 entry (no existing DECISIONS.md text was rewritten or removed).

## 18. Bootloader-level trace (IDA): the actual physical source of `ro.boot.hwc`

**Trigger:** §17.2 stated plainly that no bootloader-partition binary (`abl.elf`/`xbl`/`aop`) had ever been
opened or strings-dumped in this project, and that this was "the single largest evidentiary gap" for the
eFuse-vs-partition-vs-constant question. This section closes that gap: the four bootloader-stage binaries from
the owner's own flashed firmware (`flame_in_global_images_OS1.0.2.0.UGUINXM_20241216.0000.00_14.0_in_efb97b7c6e.tgz`)
were opened in IDA Pro (Hex-Rays decompiler) for the first time in this project's history, and the literal string
`androidboot.hwc` was traced to the exact function and table that produces it.

### 18.1 Method

- `cmp_os1/bootloader/.../images/abl.elf` opened directly in IDA; auto-detected correctly as an ARM(64) ELF, 3
  segments (`0x10001000-0x100bb000` code, `0x100bb000-0x100dc000` data/rodata, `0x100dc000-0x100dd000` bss). No
  `load_options` override was needed for this file.
- `xbl_config.elf` and `xbl_s.melf` do **not** carry a standard ELF machine field IDA's loader recognizes
  (`Undefined or unknown machine type 1` — Qualcomm's bootloader-stage ELF headers are non-standard); both had to
  be force-loaded with `load_options={"file_type": "Binary File", "processor": "arm"}` to get a strings/code view
  at all. `aop.mbn` was not opened — the finding below fully answers the question from `abl.elf` alone and the
  owner's priority order marked `aop.mbn` lowest/unlikely-relevant.
- Inside `abl.elf`: enumerated all 2,527 extracted strings, filtered for `hwc` (79 hits), then used `Xrefs.to_item`
  on each hit to find the referencing code, then `Pseudocode.get_text` (Hex-Rays) to decompile the owning
  function(s).

### 18.2 Finding 1 — the literal `androidboot.hwc=` strings are a 36-row compiled-in table, not a single constant

`abl.elf`'s string pool (rodata segment, `0x100bb3b0`–`0x100bd9f8`) contains **37 literal occurrences** of
`androidboot.hwc=`, spaced exactly **280 bytes apart** — i.e., one per entry of a fixed-size C struct array, plus
one more generic `"Unknown"` fallback referenced separately (`0x100b1467`). Dumping the struct array at its base
(`aFlame_1`, `0x100bb370`, 36 entries × 280 bytes = `0x24` rows, matching the loop bound `i < 0x24` seen in §18.3
below) gives, reading the `board_id` field (offset **+164**, a `DWORD`), the `board_id_hwlevel` field (offset
**+160**, a `DWORD`), and the literal ASCII token at offset **+64** of each entry:

| row i | board_id | hwlevel | literal token at entry+64 |
|---|---|---|---|
| 0–5 | 256 (0x100) | 0–5 | `" androidboot.hwc=CN"` |
| 6–11 | 512 (0x200) | 0–5 | `" androidboot.hwc=CN"` |
| 12–17 | 768 (0x300) | 0–5 | `" androidboot.hwc=India"` |
| 18–23 | 1024 (0x400) | 0–5 | `" androidboot.hwc=India"` |
| 24–29 | 1280 (0x500) | 0–5 | `" androidboot.hwc=Global"` |
| 30–35 | 1536 (0x600) | 0–5 | `" androidboot.hwc=Global"` |

So in **this exact ABL binary** (the one on the owner's own flashed OS1.0.2.0 firmware) there are only ever
**three possible `hwc` values** (`CN`/`India`/`Global`), and which one a given boot gets is purely a function of
two integers, `board_id` and `board_id_hwlevel`, looked up against this compiled-in table — **not** a single
hardcoded constant, and **not** anything read at the moment of cmdline assembly from a fuse register directly in
this code.

### 18.3 Finding 2 — where `board_id`/`board_id_hwlevel` themselves come from: `GetBoardidFromSmem`, and ABL's own debug log calls it an "adc value"

The table lookup lives in `sub_10039978` (`0x10039978-0x1003a838`), which the binary's own embedded debug strings
identify as the hw-config/cmdline builder (`"get_hwconfig_cmiline boardid_info start\n"`,
`"get_hwconfig_cmdline product_name: %s, board id =%d, board_id:%d ,board_id_hwlevel:%d\n"`,
`"get_hwconfig_cmdline not found, set unknow\n"`). Decompiled (Hex-Rays), the relevant loop is:

```c
for ( i = 0; i < 0x24; ++i ) {
  v12 = (void *)sub_10009CB4(a1: &aFlame_1[280 * i]);
  if ( v12 == nullptr
    && *(_DWORD *)&aFlame_1[280 * i + 164] == *(_DWORD *)(qword_100C02A8 + 44)   // board_id
    && *(_DWORD *)&aFlame_1[280 * i + 160] == *(_DWORD *)(qword_100C02A8 + 52) ) // board_id_hwlevel
  {
    ... /* copies aFlame_1[280*i+64] ("androidboot.hwc=...") plus the row's other
           androidboot.* tokens (rfid, name, etc. at offsets 32/96/128/184/216/248)
           into the cmdline-building output parameters */
    v25 = 1;
    break;
  }
}
if ( v25 == 0 ) {
  ... /* falls back to the generic " androidboot.hwc=Unknown" string at 0x100b1467 */
}
```

`qword_100C02A8` is the pointer this loop reads `board_id`/`board_id_hwlevel` from (at byte offsets +44/+52 of the
pointee struct). Its only writer in `abl.elf` is `sub_10018418` (`0x10018418-0x100185ec`), which the surrounding
caller's own debug strings name explicitly: `"GetBoardidFromSmem, LocateProtocol ERROR: %d\n"` /
`"GetBoardidFromSmem, GetAddr ERROR: %d\n"`. Decompiled:

```c
__int64 __fastcall sub_10018418(__int64 a1)  // "GetBoardidFromSmem"
{
  ...
  v2 = LinuxLoader_gBS->LocateProtocol(Protocol: &LinuxLoader_gEfiSmemProtocolGuid, ...);
  ...
  v3 = (*(... **)(*(_QWORD *)(v7 - 16) + 16LL))(a1: 135 /* SMEM item id */, a2: v7-28, a3: v7-24);
  ...
  if ( *(_QWORD *)(v7 - 24) != 0 ) {
    qword_100C02A8 = *(_QWORD *)(v7 - 24);
    LinuxLoader_DebugPrint(ErrorLevel: 0x40u,
      Format: "read adc value: board id =%d, product_id:%d\n",
      *(_DWORD *)(qword_100C02A8 + 44), *(_DWORD *)(qword_100C02A8 + 48));
    v11 = sub_10018728(a1, a2: qword_100C02A8);
  }
  ...
}
```

So, **in ABL's own words** (its own compiled-in debug-log format string, not an inference by this project):
`board_id` is explicitly logged as `"read adc value: board id =%d..."`. The mechanism is: ABL calls Qualcomm's
custom UEFI **SMEM** protocol (`LinuxLoader_gEfiSmemProtocolGuid`, "Shared Memory" — the standard Qualcomm
inter-processor/inter-bootloader-stage shared-memory region) and asks for **SMEM item 135**, which returns a
pointer to a small struct that some *earlier* boot stage already populated; ABL just reads two `DWORD` fields out
of it (`+44` = `board_id`, `+52` = `board_id_hwlevel`, also `+48` = `product_id`) and labels them, in its own log
string, as an **ADC (analog-to-digital converter) reading**.

Confirming this is really the final-cmdline path and not some unrelated log: the direct caller of the whole
`sub_10039978` table-lookup routine (inside the master cmdline-assembly function `sub_100334D8`) wraps the call
with its own debug string literally reading `" boardid cmdline start1\n"`, immediately after first calling
`sub_10018418` ("GetBoardidFromSmem") itself and logging `" GetBoardidFromSmem fail\n"` on error — i.e., this is
the live kernel-cmdline-construction code path, executed on every boot, not dead/debug-only code.

### 18.4 Finding 3 — no QFPROM/eFuse code path anywhere near this logic in `abl.elf`

A repo-first full-string search of `abl.elf` for `qfprom`/`efuse`/`fuse`/`otp`/`devinfo`/`oem_config`/`oem_id`
(the exact terms the owner's brief asked to check) found:
- **Zero** occurrences of `qfprom`, `efuse`, or `otp` as a standalone concept tied to board/region identity.
- Six `fuse`-containing strings, all unrelated to `hwc`/board-id: `KeyMasterSetRotAndBootState: SetFuse
  (TZ_HLOS_IMG_TAMPER_FUSE) fails!`, `...TZ_HLOS_TAMPER_NOTIFY_FUSE...`, and four `LocateProtocol failed for
  SetFuse!`/`GetFuse!`/`ScmSipSysCall failed for SetFuse!`/`GetFuse!` strings — these belong to KeyMaster's
  anti-rollback/tamper-notify TrustZone fuse calls (a completely different subsystem), not to the
  `GetBoardidFromSmem`/`aFlame_1` code path traced above. No xref chain connects any of these six strings to
  `sub_10018418` or `sub_10039978`.
- One `devinfo` string (`"Unable to Update DevInfo\n"`), unrelated to the boardid/hwc path (belongs to a
  different boot-partition-slot/DevInfo-update routine elsewhere in ABL).
- No `oem_config`/`oem_id` strings at all.

So **within `abl.elf` itself**, there is no call to a fuse/QFPROM read function anywhere in or near the code that
produces `androidboot.hwc` — the value ABL emits comes from the SMEM-sourced `board_id`/`board_id_hwlevel` pair
plus the compiled-in 36-row table, full stop, as far as this binary's own code goes.

### 18.5 Finding 4, corroborating but incomplete — `xbl_s.melf` (the stage before ABL) has the SMEM/ADC infrastructure consistent with being the actual writer, but this project did not get a full decompiled trace of the write itself

Since ABL only *reads* SMEM item 135 and the value must be *written* by an earlier stage, `xbl_s.melf` (XBL
Secure, the stage immediately before ABL in the PBL→XBL→ABL chain) was opened as a secondary check (it would
not load as a standard ELF — `Undefined or unknown machine type 1` — and had to be force-loaded as a raw ARM
binary, which limited IDA's own auto-analysis/symbolication for this file compared to `abl.elf`). Its string pool
does contain:
- Genuine SMEM runtime-allocator internals: `smem_alloc: SMEM is not init`, `smem_get_addr: SMEM is not
  initialized...`, source-path strings under `/sources/external_teams/core/mproc/smem/src/...` — i.e., this
  binary links the real SMEM implementation, not just a client stub.
- A literal string `sbl1_hw_platform_smem` (SBL1 = Qualcomm's legacy/internal name for this early secure-boot
  stage) — by name, exactly the kind of routine that would populate a "hw platform" SMEM item for later stages
  to read.
- Real ADC infrastructure: `adc_read error: %d. %s %d`, `ADC %s sts:%d`, `VAdc - conversion timed out`, `VAdc -
  invalid ADC`, plus the PMIC VADC channel/device-tree strings also seen in `xbl_config.elf`.
- **No** literal `hwc`, `boardid`, `board_id`, `qfprom`, or `efuse` string anywhere in `xbl_s.melf`'s string pool.

**This is corroborating evidence, not a completed trace**: it shows `xbl_s.melf` has the exact kind of machinery
(SMEM + ADC + a function literally named `sbl1_hw_platform_smem`) that would be needed to be the writer ABL's
`GetBoardidFromSmem` reads from, consistent with the ADC read happening one stage earlier as the task brief
anticipated. But because this binary's non-standard ELF header prevented IDA from building proper
function/symbol/xref analysis the way it did for `abl.elf` (no xrefs resolved to either `sbl1_hw_platform_smem`
or `adc_read error...`), **this project did not obtain a decompiled, address-level view of the literal ADC pin(s)
or register(s) sampled, nor absolute proof that `sbl1_hw_platform_smem` is the SMEM item 135 writer** — that
remains inferred from naming and from ABL's own "adc value" log label, not shown instruction-by-instruction the
way §18.2/§18.3 are for `abl.elf`. `aop.mbn` was not opened at all (lowest priority per the brief, and
unnecessary once `abl.elf` answered the core question).

### 18.6 Calibrated verdict

| Question | Answer | Shown directly in this binary vs. inferred |
|---|---|---|
| Does `abl.elf` itself read a QFPROM/eFuse register to produce `androidboot.hwc`? | **No.** | **Shown directly**: the only code path producing the string is the SMEM-read + 36-row table lookup traced in §18.2–§18.3; a full string search for fuse/QFPROM/OTP terms (§18.4) finds no code path connecting any fuse/QFPROM call to this logic anywhere in `abl.elf`. |
| Is `ro.boot.hwc` a hardcoded single constant baked into this ABL build? | **No** — it is a **3-way compiled-in table** (`CN`/`India`/`Global`), selected by `board_id`/`board_id_hwlevel`, not one fixed string. | **Shown directly**: the 36-row `aFlame_1` table dump in §18.2. |
| Is `board_id`/`board_id_hwlevel` a value ABL computes/reads itself at cmdline-build time? | **No.** It is handed to ABL, already-computed, via a Qualcomm SMEM shared-memory lookup (item 135); ABL only matches it against its own table. | **Shown directly**: `GetBoardidFromSmem`/`sub_10018418` decompiled in §18.3, including the exact SMEM protocol GUID and item-id constant. |
| Does ABL's own code say what *physically* produces `board_id`? | **Yes, in its own words**: ABL's debug-log format string for this exact value is `"read adc value: board id =%d, product_id:%d\n"` — i.e., ABL's own developers labeled this an ADC (analog-to-digital converter) reading. | **Shown directly** (it is a literal string inside `abl.elf`, at the exact log call that follows the SMEM fetch), but note this is ABL's *label* for a value it received from SMEM — ABL does not perform the ADC sampling itself in this binary. |
| Is the actual ADC sampling / SMEM-item-135 write traced down to the exact pin/register? | **No — this remains unconfirmed.** `xbl_s.melf` has the right kind of SMEM+ADC infrastructure and a function literally named `sbl1_hw_platform_smem` (§18.5), consistent with being the writer, but this project's analysis of that file did not resolve function-level xrefs/decompilation the way it did for `abl.elf`, so the exact write site and the exact physical ADC channel/pin were **not** shown instruction-by-instruction. `aop.mbn` and a proper (non-forced) disassembly of `xbl_s.melf`/`xbl_config.elf` were not pursued further, as they were not needed to answer the question that mattered (see next row). |
| **Does this change this project's practical conclusion — is `ro.boot.hwc` reachable/changeable by anything this project's repack touches (`system`/`vendor`/`product`/`system_ext`)?** | **No — confirmed even more strongly than before.** The value is assembled entirely inside the bootloader chain (`xbl_s`→SMEM item 135→`abl.elf`'s compiled-in 36-row table), via a board-identification signal ABL's own code labels an ADC reading, matched against a table **compiled into this specific `abl.elf` image** — none of this lives in any partition this project's repack ever modifies. | **Shown directly** for the `abl.elf` half of the chain (§18.2–§18.4); the unresolved `xbl_s.melf` write-site detail (§18.5) does not weaken this conclusion, since either way (ADC pin strap sampled fresh each boot, or some other per-unit hardware signal) the source sits strictly upstream of every partition this project repacks. |

**Plain-language summary of what changed from §17:** §17 could only say "bootloader/cmdline-sourced, physical
origin undetermined." This section **replaces "undetermined" with a specific, decompiled mechanism**: it is
**not** a QFPROM/eFuse row (no such code path exists in `abl.elf`), and it is **not** a single hardcoded value
either — it is a **board-identification value ABL's own code calls an "adc value," looked up against a 3-way
compiled-in regional table** (`CN`/`India`/`Global`) baked into this exact `abl.elf` build. The owner's unit
reads `board_id` 256 or 512, which this binary's table maps to `CN` — consistent with the India/Global rows
existing in the very same binary for other board-ID ranges, i.e., this is the same ABL build Xiaomi ships across
regional SKUs of `flame`, differing only in which hardware board-ID value each physical unit carries. One
genuine gap remains open and is stated plainly rather than papered over: the exact ADC pin/register and the
precise instruction that writes SMEM item 135 were not traced past `xbl_s.melf`'s string-level evidence, because
that file's non-standard ELF header prevented the same depth of IDA analysis achieved for `abl.elf`. That residual
gap does not change the project's practical conclusion, which was already established in §17.1 and is now
reinforced by direct binary evidence.

### 18.7 Housekeeping

Per this project's existing convention: no firmware blobs or binary artifacts (`abl.elf`, `xbl_config.elf`,
`xbl_s.melf`, `.i64` IDA databases, or any extracted bootloader content) were added to version control for this
section. Nothing under `bundle/`, `jadx_src/`, `apks_out/`, or any previously-committed `cmp_os1/` content was
modified. This update's only new material is this report section and the short dated follow-up note appended to
`analysis/DECISIONS.md`'s 2026-12-28 entry.
