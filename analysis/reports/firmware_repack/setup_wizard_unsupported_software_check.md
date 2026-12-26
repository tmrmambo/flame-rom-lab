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
