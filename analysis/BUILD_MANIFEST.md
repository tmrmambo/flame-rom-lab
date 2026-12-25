# Patched APK build manifest (2026-12-04)

Built by ci\build_all.py from the ORIGINAL apks (HyperOS 3.0.303.0.WGUINXM) with analysis\patches\<pkg>.json, signed with the local key (cert sha256 30:B4:F9:9B...).
Verification = the output APK was decoded again and every patched method contains exactly the intended instructions; every changed dex keeps its class count; no non-dex entry changed.
NOT verified: ART bytecode verification, runtime behaviour, the self-sign + allow-list route on a phone.

| package | partition path | original bytes | patched bytes | patches | changed dex | verified | sha256 |
|---|---|---|---|---|---|---|---|
| com.android.camera | product/priv-app/MiuiCamera/MiuiCamera.apk | 169752321 | 168786385 | 5 | classes2.dex, classes4.dex | yes | 9198dacfaa8c4d82c9e426434169b79273654de4c56945336bfb99e3a1420c1d |
| com.android.thememanager | product/app/MIUIThemeManagerGlobal/MIUIThemeManagerGlobal.apk | 64068448 | 64517975 | 8 | classes2.dex, classes3.dex, classes8.dex, classes9.dex | yes | c48fd28fec3155c1ce6813e4da18856dd3b5a2eeb6240d8670c9ae0f7557d10f |
| com.lbe.security.miui | system_ext/priv-app/AuthManager/AuthManager.apk | 9581220 | 9499177 | 1 | classes.dex | yes | eba84be48e7cdb8a1128c20d1461089e6ec0d5b0336b84529977ab87dc51a2be |
| com.miui.core | product/app/XmsCore/XmsCore.apk | 4280762 | 4380115 | 7 | classes.dex | yes | 0e2ffd673ffdac6a8c6d861fa9bac58308041858f903296a81ecf4776b8f0421 |
| com.miui.home | product/priv-app/MiuiHome/MiuiHome.apk | 25282819 | 25329128 | 9 | classes.dex, classes2.dex | yes | bd24200e98d84272fe5064db36a3e23bff031a2b08a1bf1770b1ecbb5452f1b1 |
| com.miui.powerkeeper | system_ext/app/PowerKeeper/PowerKeeper.apk | 5996503 | 6614597 | 5 | classes.dex | yes | cdd41d27b9fb728f940631023fa27ad7b3efa9da5fbb7a25da4b16875f8fde6b |
| com.miui.securitycenter | product/priv-app/MIUISecurityCenterGlobal/MIUISecurityCenterGlobal.apk | 97849755 | 98845481 | 34 | classes.dex, classes2.dex, classes3.dex, classes4.dex | yes | d2f2416ba990b12b611f9a55f056b6a0fee71b735679f33fb3185085e1708107 |
| com.miui.securitycore | product/app/SecurityCoreAdd/SecurityCoreAdd.apk | 37181590 | 36932210 | 13 | classes.dex | yes | a6e7d2bc2aafba21ce93d054886bb8751e4b9d5699d413fc841e491b8084addd |
| com.xiaomi.misettings | product/priv-app/MISettings/MISettings.apk | 26099312 | 26313283 | 3 | classes.dex, classes2.dex | yes | c44397722b17d2ed9d4df0e7a00259fef6c326c268ea508da7f37296ea5dc961 |
| com.xiaomi.phone | system_ext/priv-app/HyperPhone/HyperPhone.apk | 41544012 | 41679475 | 2 | classes.dex | yes | 998de09ca40744357969e8f0f91699166a528e1dee846e0635ced52b904c846c |
| miui.systemui.plugin | product/app/MIUISystemUIPlugin/MIUISystemUIPlugin.apk | 30106432 | 29823700 | 1 | classes2.dex | yes | ed7c6c091e1e7527792873d71b86f25e4ef37489f13075f0c3e28d0372e1b86f |
| com.miui.notification | product/app/MIUINotificationCenterT/MIUINotificationCenterT.apk | 10379600 | 11131217 | 1 | classes.dex | yes | 89f35f490788a69435830f8394100ba0e42cd01740a1d8935bfcc63b133d0027 |
| com.miui.guardprovider | product/app/MIUIGuardProviderGlobal/MIUIGuardProviderGlobal.apk | 7265857 | 7346117 | 1 | classes.dex | yes | f25a48586648e004b18b69f5cc0e42bd16aef1c0dd57aa2d6b726d5e0e8aec3b |
| com.miui.daemon | system_ext/app/MiuiDaemon/MiuiDaemon.apk | 1729217 | 1819089 | 10 | classes.dex | yes | 07c9c47a13f706cfd2079b90888b20f6f97cddb0949b3ce6cbec8870cc14380f |
| com.xiaomi.joyose | mi_ext/product/app/Joyose/Joyose.apk | 2094875 | 2184192 | 33 | classes.dex | yes | 94dc820a986cf5d626d74f718e6a58e625df9362a2d88cc73d93efd95ededd85 |
| com.miui.analytics | product/app/AnalyticsCore/AnalyticsCore.apk | 1426735 | 1426518 | 14 | classes.dex | yes | 2dd27333687ec510935fd668574af1e03687115941bc5172f2d0dbd1f4cf2723 |
| com.xiaomi.finddevice | system_ext/priv-app/FindDevice/FindDevice.apk | 5519396 | 5489258 | 11 | classes.dex | yes | 3bd844fd42e308b1d134ca190db22fdbbf9ee996fe8e19e7d4b2073894750e37 |

Not in this table: com.android.htmlviewer (pilot, GitHub release pilot-htmlviewer-1, sha256 CF7E2C49...), com.android.settings (not patched), com.android.phone (not patched).

## Component-override builds (mechanism A, owner decision 2026-12-24)

Built by `ci\patch_apk_override.py` from the ORIGINAL apk with `analysis\patches_override\<pkg>.json`: FULL apktool resource decode (not dex-only), `android:enabled="false"` set on the named components, full rebuild, zipalign + signed with the same local key. Verification (`--verify`): (1) manifest line-diff asserts the ONLY change from the original is the intended `android:enabled="false"` addition(s) -- every other attribute/component/permission identical; (2) independent dex-only decode of original vs output, classes matched by their real `.class` line (not file path, since apktool's Windows case-collision `.1` suffix can land on either twin between two decodes), normalized (strip `.line`/comments, canonicalize labels, elide the baksmali default-static-value quirk) -- must be byte-identical for every class outside `patches`; (3) `aapt2 dump badging` (package/version/permissions/sdk/shared-user-id/native-code) identical. NOT verified: ART bytecode verification, runtime behaviour, install on a phone.

Known, accepted blast-radius note: unlike the dex-only `patch_apk.py` route, a FULL apktool rebuild touches far more than the manifest -- resources.arsc is regenerated and many `res/*` entries are renamed (apktool restores canonical `res/<type>/<name>.xml` names for entries the original build tool had stored under obfuscated short names like `res/-1.xml`; confirmed via the trustservice pilot: 183 content-changed + ~525 renamed entries for a 2-component edit). This is now understood as cosmetic repackaging noise, not a functional change -- the 3-step verify above is what actually proves nothing else moved.

| package | partition path | disabled components | mixed dex patches | verified | sha256 |
|---|---|---|---|---|---|
| com.xiaomi.trustservice | product/app/MiTrustService/MiTrustService.apk | rootpub.PubCertRevise, ota.SocidProvision | none (pure override) | yes (ALL OK) | fe19c3f3688437fa177b99c048fb5c6e128ae3e1992fef8d9bb0a29f83556692 |
| com.android.contacts | mi_ext/product/priv-app/MIUIContactsTGlobal/MIUIContactsTGlobal.apk | cloudbackup.ContactsCloudBackupService, MiCloudSyncDeleteContactsService, MiCloudSyncDeleteContactsReceiver, DumpLogProvider | none (pure override) | yes (ALL OK, 19194 classes compared) | fb3b06b26464516a625cb6a88b15c8c2692dc45631e67f0b333344a87382fa9c |
| com.miui.notes | product/data-app/MIUINotes/MIUINotes.apk | NotesSyncService, NoteSettingsBackupService, PushReceiver, CTAProvider, DumpLogProvider | none (pure override; also neutralized res/xml/micloud_push.xml, PushReceiver's own dead meta-data once disabled) | yes (ALL OK, 32140 classes compared) | bf574d4f6affba47db3f20a786e32782a83ef9d3fdd86eff359cfc8ca40862bc |
| com.android.settings | system_ext/priv-app/Settings/Settings.apk | com.android.settings.bootloader.HeartbeatJobService | none (pure override) | yes (ALL OK, 36834 classes compared) | 5c4fcf928ef161ae02a483d2a6d53766bcea5365bfdb8014906459964a2e5a72 |
| com.android.deskclock | product/data-app/MIUIDeskClockGlobal/MIUIDeskClockGlobal.apk | addition.backup.ClockBackupService, addition.monitor.MonitorJobScheduler, JobSchedulerService, addition.resource.ResourceLoadService, com.miui.bugreport.logprovider.DumpLogProvider | com.android.deskclock.alarm.lifepost.okhttp.ListenNewsUtil.getListenNewsFromUrl -> return-void (RecommendIntentService itself stays enabled -- no try/catch on its live alarm-firing start path) | yes (ALL OK, 18208 classes compared, 1 expected change) | ba418601a0201a4cd018f993469901bb5f08b5c53218b863f8584cd0c12d00a8 |
| com.android.systemui | system_ext/priv-app/MiuiSystemUI/MiuiSystemUI.apk | com.miui.systemui.analytics.SettingsJobSchedulerService | com.xiaomi.onetrack.util.oaid.a.a(Context) -> return-empty-string (OAID harvester entry point); com.xiaomi.onetrack.a.b.b.a(JSONObject) -> return-void (OTAdEvent.parseAdMonitor, ad-monitor URL/upload builder) | yes (ALL OK, 40467 classes compared, 2 expected changes) | 8c46a0ebd3775b3d3c647969b8763a7a4422d321ef3ce0af70051651aebe38e8 |

Blocker fixed 2026-12-25: Settings.apk references private `android:` framework drawables (zen-mode icons etc.) that apktool's bundled default framework jar lacks. Fix: installed the REAL device `framework-res.apk` (`apks_out\apk\system\system\framework\framework-res.apk`, pulled from `/system/framework/framework-res.apk`) into apktool's framework cache with `tools\jre17\bin\java.exe -jar tools\apktool\apktool.jar if <path>` (replaces framework id 1) before running `patch_apk_override.py`. No code changes needed to `patch_apk_override.py` itself -- apktool auto-resolves the newly-installed framework by package id on decode/rebuild.

## System-server jar builds (mechanism: ci\patch_jar.py, dex-only, no manifest/resources/signing)

Built by `ci\patch_jar.py` from the ORIGINAL jar (plain zip of classesN.dex, no AndroidManifest.xml/resources.arsc -- SYSTEMSERVERCLASSPATH, not the boot image) with `analysis\patches\<jar>.json`. No signing step (framework jars aren't APK-signed). Verification: (1) decode original vs. patched with baksmali, compare every class normalized for `.line`/comment noise AND the explicit-vs-implicit zero-value static-field-initializer round-trip quirk (same elision `patch_apk_override.py`'s verify already applies) -- must be byte-identical for every class outside the patch; (2) the one patched method's instruction diff must be exactly the intended addition, nothing else; (3) zip-level: entry list and every non-dex entry byte-identical to the original, only the touched classesN.dex entry differs. No `aapt2 dump badging` check applies (no manifest/resources to badge).

| jar | partition path | original bytes | patched bytes | patches | changed dex | verified | sha256 |
|---|---|---|---|---|---|---|---|
| miui-services.jar | system_ext/framework/miui-services.jar | 12585410 | 12616239 | 1 | classes.dex | yes | bb666a416c2883159b74c68cc96f506f3aa8403383776105ed958d848b3d0c0d |

Not yet wired into `analysis/repack_manifest.tsv` / `analysis/repack_remove_manifest.tsv` (separate, concurrent task owns those files) -- output is `out/miui-services.jar`, needs a new row for partition `system_ext`, path `framework/miui-services.jar` once that task picks it up.

