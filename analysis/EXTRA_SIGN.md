# Signing round: can the platform-signed packages be DELETED instead of modified?

Owner rule (2026-11-24): "Check whether the packages signed with the platform key can be only deleted, not modified. Only if it is
really necessary to modify, we think about re-signing with our own key." Re-signing with our own key is possible in principle
(bootloader unlocked), but it means re-signing ALL platform-signed APKs (269 APKs / 263 packages incl. framework-res and 38
android.uid.system packages) and replacing the cert in vendor_mac_permissions.xml. We want to avoid that.

## Facts already established (static, from the bundle)
* ONE platform certificate signs 269 APKs: sha256 c9009d01ebf9f5d0302bc71b2fe9aa9a47a432bba17308a3111b75d7b2149025
  (CN=MIUI, O=Xiaomi). It is the seinfo=platform entry in `bundle\tree\vendor\etc\selinux\vendor_mac_permissions.xml`.
  A second Xiaomi cert (d45f076f..., 55 APKs) maps to seinfo=mslg_app; 5e1299... = media; Google certs = network_stack/bluetooth/nfc.
* Per-APK certificate table: `certs_out\apk_certs.tsv`; plan joined with signing: `analysis\PLAN_SIGNING.csv`
  (columns tier,action,target,...,signed_by,uid,cert12).
* Dependents scan (package names + provider authorities of the planned removal targets, searched in ALL decompiled code of packages that stay,
  all kept manifests, all xml/rc/prop text, and permission requesters): `analysis\removal_refs.json`
  (fields: code_ref_labels, samples, manifest_refs, tree_refs, xml_to_clean, perm_users_kept). Absence of references is evidence, not proof
  (reflection / string concatenation / intents by action are not found by this scan; check actions with `python ci\labq.py acts <action>`).
* Framework jars (miui-services.jar, miui-framework.jar, services.jar, ...) are NOT APK-signed: patching them needs no signing key,
  only a rebuilt dex and removal of stale oat/vdex/odex. System-server code is decompiled: `jadx_src\miui-services`, `miui-framework`, `services`.
* Without the platform key we cannot: modify any platform-signed APK, replace one by a stub that keeps its uid/permissions.
  We CAN: delete a package (plus its entries in privapp-permissions / sysconfig / default-permissions xml), change properties and rc files,
  edit hosts, delete or add overlay-free resources, patch jars, add sysconfig xml (component-override etc. - support still UNVERIFIED, see D6).

## Your job for every package assigned to you
Decide ONE of these (and give the evidence as `<label>/<path>:<line>` or manifest/xml path):
* DELETE-OK        - removing the package is safe; list the xml/config entries to clean (privapp-permissions, sysconfig, default-permissions, preferred apps, cust_features...).
* DELETE-GUARDED   - removing is safe only because specific callers are guarded; name them (class:line) and say what the user would see (dead entry, log spam, nothing).
* NEUTRALIZE       - cannot delete (system role / many real dependents) but its upload/ads/cloud behaviour can be switched off WITHOUT editing its APK:
                     say how (prop, Settings key, sysconfig component-override, hosts block, removing a *different* package, rc service disable) and what remains.
* MUST-MODIFY      - no other way; state the minimal change (class/method/resource or manifest flag), why alternatives fail, and the consequence
                     (needs platform key -> re-sign scope).
Never say DELETE-OK just because nothing in the bundle mentions the package: check `analysis\removal_refs.json`, `python ci\labq.py who <pkg>`,
and grep the decompiled code with `python ci\jgrep.py all "<package or authority>" --files`.
Owner decisions apply (analysis\DECISIONS.md): Qualcomm components are not touched; Xiaomi MiPush may go; plain connectivity checks may stay.
Local_exec tip: the policy filter blocks commands whose TEXT contains words like the unix privilege-escalation command, mkfs/fsck/dump/simg/img2 - even inside a regex.
Use the dedicated search tool or write_file for such text. Write report.md and ledger.csv EARLY, update as you go, and always end with the 250-word reply.
