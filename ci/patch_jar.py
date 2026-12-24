#!/usr/bin/env python3
"""patch_jar.py <in.jar> <spec.json> <out.jar> [--keep-work] [--cache]
Dex-only patching for a boot-classpath / SYSTEMSERVERCLASSPATH system-server JAR (miui-services.jar, services.jar, ...),
as opposed to ci/patch_apk.py which patches an APK (zip containing AndroidManifest.xml + resources.arsc + dexes, apktool-decoded).
A system-server jar is just a plain zip of classesN.dex with NO manifest and NO resources, so apktool's decode (which
expects/assumes an APK shape) is not used here. Decode/rebuild instead goes straight through baksmali/smali on the
extracted dex files. Reuses patch_apk.py's pure text-manipulation functions UNCHANGED (_method_span, replace_method,
edit_method, instruction_lines, check_method, find_class_file, body_for) -- those already operate on smali source text
only and know nothing about the container format, so no changes were needed there to make them jar-safe.

Container handling differs from patch_apk.py in two ways:
  1. decode(): extract classesN.dex from the jar zip with Python's zipfile, run baksmali on each dex separately into
     smali_classesN/ (smali/ for classes.dex itself) -- same directory naming convention patch_apk.py already expects
     from apktool, so find_class_file()'s smali_dirs walk works unmodified.
  2. rebuild(): run smali on each changed smali_classesN/ directory back into a dex, then splice ONLY those dex entries
     into the ORIGINAL jar zip (everything else -- MANIFEST.MF if present, other dex, directory order, compression,
     timestamps -- byte-identical), exactly like patch_apk.py's dex-swap. NO signing step: framework jars are not
     APK-signed (analysis/EXTRA_SIGN.md), so there is no zipalign/apksigner pass and no --no-sign flag needed.

STATUS AS OF 2026-12-25: WRITTEN BUT NEVER RUN. Two infra gaps block actually exercising this on miui-services.jar:
  (a) the real miui-services.jar binary was never retained locally -- analysis/jadx_targets.txt pulled it only
      through the REMOTE CI firmware mount (ci/jadx_job.sh, /mnt/lab, bash-only) to decompile for JADX, then deleted
      it (jadx_job.sh's `rm -rf "$d"` after each target); it was never added to analysis/apks_list.txt, so
      ci/apks_job.sh never copied a durable local binary copy the way it did for every APK target.
  (b) tools/smali/{baksmali,smali}.jar do not exist yet: ci/fetch_local_tools.py's fetch step (GitHub
      google/smali "latest" release) returned tag 3.0.6 with ZERO asset files -- that project no longer publishes
      prebuilt jars as GitHub release assets. A working source (Maven Central com.android.tools.smali:smali /
      :baksmali "fat" jars, or JesusFreke/smali's older releases) needs to be picked before this script can run.
Neither gap is an ART/boot-image problem -- miui-services.jar is confirmed SYSTEMSERVERCLASSPATH, NOT boot image
(analysis/SUBAGENT_BRIEF.md line 18), so a plain dex-level patch + stripping this jar's own stale oat/vdex/odex is
all ART needs; no boot image rebuild is implicated. Both gaps are pure "fetch the bytes" problems, solvable next
session. Do not treat this file as verified; treat it as the ready-to-run engine once (a) and (b) are resolved.

Spec: same PATCH A / PATCH B schema as patch_apk.py (see its own docstring); this script does not read "package" from
the spec (jars have none) -- it uses "jar" (informational) instead.
"""
import os, sys, re, json, shutil, subprocess, zipfile, tempfile
R = r"C:\Users\mujica\flame-lab"
JAVA = os.path.join(R, "tools", "jre17", "bin", "java.exe")
SMALI_DIR = os.path.join(R, "tools", "smali")
BAKSMALI = os.path.join(SMALI_DIR, "baksmali.jar")
SMALI = os.path.join(SMALI_DIR, "smali.jar")

sys.path.insert(0, os.path.join(R, "ci"))
from patch_apk import (  # noqa: E402  -- reuse the container-agnostic smali text engine as-is
    body_for, _method_span, replace_method, edit_method, instruction_lines, check_method, find_class_file, _CLS_INDEX,
)


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print("COMMAND FAILED:", " ".join(cmd)[:200]); print(r.stdout[-1500:]); print(r.stderr[-1500:]); sys.exit(1)
    return r.stdout + r.stderr


def _require_tools():
    missing = [p for p in (BAKSMALI, SMALI) if not os.path.exists(p)]
    if missing:
        raise SystemExit(
            "missing tool jar(s): " + ", ".join(missing) +
            " -- google/smali's current GitHub release ships no jar assets (confirmed 2026-12-25, tag 3.0.6, 0 assets); "
            "fetch com.android.tools.smali:{smali,baksmali} 'fat' jars from Maven Central (or an older JesusFreke/smali "
            "release) into tools/smali/ before running this script."
        )


def dex_names_in_jar(jar_path):
    zi = zipfile.ZipFile(jar_path)
    names = sorted(n for n in zi.namelist() if re.fullmatch(r"classes\d*\.dex", n))
    if not names:
        raise SystemExit("no classesN.dex found in " + jar_path + " -- not a dex-containing jar?")
    return names, zi


def smali_dir_for_dex(dexname):
    # classes.dex -> smali/ ; classes2.dex -> smali_classes2/ ... (same convention apktool/find_class_file expects)
    if dexname == "classes.dex":
        return "smali"
    n = dexname[len("classes"):-len(".dex")]
    return "smali_classes" + n


def decode(jar_in, dec):
    """Extract every classesN.dex and baksmali-disassemble each into its own smali(_classesN) dir under dec/."""
    _require_tools()
    names, zi = dex_names_in_jar(jar_in)
    os.makedirs(dec, exist_ok=True)
    dex_tmp = os.path.join(dec, "_dex_in")
    os.makedirs(dex_tmp, exist_ok=True)
    for n in names:
        dexpath = os.path.join(dex_tmp, n)
        with open(dexpath, "wb") as f:
            f.write(zi.read(n))
        outdir = os.path.join(dec, smali_dir_for_dex(n))
        run([JAVA, "-jar", BAKSMALI, "disassemble", "-o", outdir, dexpath])
    return names


def rebuild_dex(dec, dexname):
    _require_tools()
    outdir = os.path.join(dec, smali_dir_for_dex(dexname))
    outdex = os.path.join(dec, "_rebuilt_" + dexname)
    run([JAVA, "-jar", SMALI, "assemble", "-o", outdex, outdir])
    return outdex


def main():
    jar_in, spec_f, jar_out = sys.argv[1:4]
    keep = "--keep-work" in sys.argv
    spec = json.load(open(spec_f, encoding="utf-8"))
    os.makedirs(os.path.join(R, "tmp"), exist_ok=True)
    work = tempfile.mkdtemp(prefix="patchjar_", dir=os.path.join(R, "tmp"))
    dec = os.path.join(work, "dec")
    print("decode (baksmali, dex-only, no manifest/resources in a system-server jar) ...", flush=True)
    dex_names = decode(jar_in, dec)
    smali_dirs = [smali_dir_for_dex(n) for n in dex_names]

    changed_dex = set()
    applied = []
    for p in spec.get("patches", []):
        if p.get("status") == "SPEC ONLY":
            raise SystemExit("spec entry marked SPEC ONLY (not finalized against real smali) -- refusing to run: " + json.dumps(p)[:200])
        found = find_class_file(dec, smali_dirs, p["class"])
        if not found:
            raise SystemExit("class not found: " + p["class"])
        d, fp = found
        t = open(fp, encoding="utf-8").read()
        if "edits" in p:
            t2, n, cnt = edit_method(t, p["method"], p["desc"], p["edits"])
            if n != 1:
                raise SystemExit(f"{p['class']}.{p['method']}{p['desc']}: matched {n} methods (expected 1)")
            for k, e in enumerate(p["edits"]):
                if cnt[k] != e.get("expect", 1):
                    raise SystemExit(f"{p['class']}.{p['method']}: edit {k} {e['find']!r} applied {cnt[k]}x, expected {e.get('expect', 1)}")
            applied.append(f"{d}: {p['class']}.{p['method']}{p['desc']} -> {len(p['edits'])} line edit(s) {cnt}")
        else:
            t2, n = replace_method(t, p["method"], p["desc"], p["body"], p)
            if n != 1:
                raise SystemExit(f"{p['class']}.{p['method']}{p['desc']}: matched {n} methods (expected 1)")
            okc, got = check_method(t2, p["method"], p["desc"], body_for(p)[1])
            if not okc:
                raise SystemExit(f"{p['class']}.{p['method']}: body check FAILED, instructions left: {got}")
            applied.append(f"{d}: {p['class']}.{p['method']}{p['desc']} -> {p['body']}")
        open(fp, "w", encoding="utf-8", newline="\n").write(t2)
        changed_dex.add(d)
    for a in applied:
        print("  patched", a)

    print("rebuild changed dex with smali ...", flush=True)
    newdex = {}
    for d in changed_dex:
        dexname = next(n for n in dex_names if smali_dir_for_dex(n) == d)
        outdex = rebuild_dex(dec, dexname)
        newdex[dexname] = open(outdex, "rb").read()

    print("splice into original jar (everything else byte-identical) ...", flush=True)
    zi = zipfile.ZipFile(jar_in)
    with zipfile.ZipFile(jar_out, "w") as zo:
        for info in zi.infolist():
            data = newdex.get(info.filename)
            if data is None:
                data = zi.read(info)
            ni = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            ni.compress_type = info.compress_type
            ni.external_attr = info.external_attr
            zo.writestr(ni, data)
    print("OUT", jar_out, os.path.getsize(jar_out))
    print("NOTE: no signing step (framework jars are not APK-signed). At repack time also delete this jar's own")
    print("      stale .odex/.vdex/.art siblings so ART recompiles from the patched dex at next boot; it is")
    print("      SYSTEMSERVERCLASSPATH, not the boot image, so no boot-image rebuild is implicated.")
    if not keep:
        shutil.rmtree(work, ignore_errors=True)
    else:
        print("work dir:", work)


if __name__ == "__main__":
    main()
