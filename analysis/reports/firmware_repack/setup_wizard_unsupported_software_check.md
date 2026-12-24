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
