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
