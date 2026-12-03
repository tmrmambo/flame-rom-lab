# PATCH BRIEF (read after SUBAGENT_BRIEF.md; this file is for the "write the APK patches" round)

## Goal
For each assigned package write a PATCH SPEC (JSON) that makes the package **unable to talk to the network on its own**
(no upload, no telemetry, no ads, no cloud config pull, no self-update, no push registration), while **every daily function keeps working**
(see the "must keep" list per package in your task). Owner policy: delete > patch > component-override > hosts. These packages are the ones that
cannot be deleted. The patched APK is re-signed with the owner's local key and allow-listed; nothing is flashed in this round.

## Tools: ONLY local_exec (load_skill('local_exec') first). Do NOT call allow_folder. Windows PC, project C:\Users\mujica\flame-lab
* Original APKs: apks_out\apk\<partition><path>   (the downloaded originals, read-only)
* DECODED SMALI (the truth, read-only reference): tmp\dec_cache\<ApkName>_<size>\smali, smali_classes2, ...   (apktool, no resources)
* jadx sources (readable Java, but names are NOT real): jadx_src\<package>\sources\...
* helper: python ci\smali_find.py <cache_dir> str|cls|meth|show|callers ...   (run with no args for usage). Long scans of camera/securitycenter can take 60-100 s: use start_process + read_output, one run_command is limited to ~100 s.
* patch tool: python ci\patch_apk.py <orig.apk> <spec.json> <out.apk> --cache --no-sign   (decodes via cache, applies the spec, REBUILDS the dex = proves the smali assembles; writes an UNSIGNED test apk). Write test outputs ONLY to out\test\. Do NOT sign, do NOT touch keys\.
  Read the docstring at the top of ci\patch_apk.py for the spec format (PATCH A = replace a whole method body; PATCH B = line edits inside a method).
* Reports of earlier rounds hold the analysis you build on: reports\<ID>\report.md + ledger.csv (names are given in your task). They quote JADX names and line numbers.

## THE TRAP: jadx names are not real names
jadx renames packages/classes/methods (p029j1.b is really j1/b.smali = class j1.b; C3085a0 is really a0; a method like m1234m is some original name).
Your spec must use the REAL names + the REAL descriptor taken from the smali. Workflow per patch point:
1. read the jadx file the earlier report cites, understand what the method does;
2. find the same class in smali: `smali_find.py <cache> str "<a unique string constant of that class>"` (URLs, log tags, prefs keys are the best anchors), or `cls`/`meth`;
3. `smali_find.py <cache> show <real.class> <method>` and confirm it is the same logic (same constants, same invokes);
4. write the patch with the descriptor copied from the smali `.method` line.
The tool refuses to run if the class or method is not found exactly once, and checks the body afterwards, but it cannot tell if you picked the WRONG class: you must confirm by reading the smali.

## How to choose the cut (in order)
1. Cut at a CHOKE POINT: the method that starts the job/worker/request (return-void), or the one network call wrapper (HTTP execute) — fewest patches that provably stop every egress of that feature.
2. Check the CALLERS of every method you neutralise (`callers`): a method that returns an object/boolean/list: do callers dereference the result? `return-null` on something that is dereferenced = NullPointerException = crash. Return what a "no data / offline / disabled" answer would be. If unsure use the smallest edit (PATCH B) or cut one level higher.
3. Application.onCreate / Application.attachBaseContext / ContentProvider.onCreate / static initialisers run on EVERY start of the process. Flag every patch on that path and make sure the app still starts (a crash there = boot loop for system apps).
4. PATCH B (line edits) is for surgical cases (remove one invoke inside a long method). The ART verifier will reject a method with inconsistent registers (a deleted invoke whose result is used by a following move-result, a removed new-instance still used, ...): never delete an invoke that has a following `move-result` unless you also fix that; the assembler does NOT catch this, the phone would. Prefer whole-body replacement when in doubt.
5. Do not change manifests, resources, native libs, signatures. Do not touch permission-related UI logic that the daily functions need.
6. Also list what you did NOT cover: after your patches, scan the app's OWN packages (not SDK libs) for remaining network sinks (java/net/URL;->openConnection, okhttp3 newCall/execute, HttpURLConnection, Socket, WebView loadUrl with http, ContentResolver into other vendors' sync, startService of push, FirebaseApp/Analytics init, OneTrack createInstance, etc.) and say for each remaining site: dead / user-initiated only / needs a patch (then add it).

## Deliverables (per assigned package)
* analysis\patches\<package>.json   (the spec; must run clean with --no-sign: show the tool's output)
* reports\<ID>\report.md starting with a TABLE: patch # | real class.method+desc | jadx ref (file:line) | what it stops | what could break (callers checked: list) | on Application start path? yes/no | confidence (CONFIRMED-BY-SMALI / PLAUSIBLE) | what a phone test must see (logcat string / traffic)
  then: "Not covered" (remaining sinks), "Must keep -> evidence that it still works" (the call chain of each must-keep function, and that no patch is in it), "Needs a phone".
* complete() with at most 200 words: package, number of patches, tool result, open risks.
Never invent: say "not read" for anything you did not open. Everything is static; nothing runs.

## Signing facts you should know (do not re-analyse)
* The patched APK is signed by the owner's key and listed in <customized-permissions> allow-lists (platform-signature grants, uid join, seinfo=platform).
* Do not change <uses-sdk>, package name, sharedUserId (resources are untouched anyway).
* Keep each patch independent: one failing/removed patch must not require another.
