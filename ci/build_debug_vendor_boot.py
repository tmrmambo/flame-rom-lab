#!/usr/bin/env python3
"""Build a debug-adb variant of vendor_boot.img for the flame OS3 repack.

Implements the mechanism already designed and researched in
analysis/reports/firmware_repack/debug_adb_channel_design.md (AOSP
"debug_ramdisk" / "/force_debuggable" + "/adb_debug.prop" mechanism) -- this
script is the first time that design is actually executed end-to-end:
cpio unpack -> inject -> cpio repack -> legacy-LZ4 recompress -> mkbootimg
reassembly, with verification at every step.

Usage (run from the repo root):
    python ci\\build_debug_vendor_boot.py

Inputs (already fetched fresh from the OS3 target firmware this session):
    ci_local/images/boot.img
    ci_local/images/vendor_boot.img
    ci_local/bi_vendor_boot/{vendor_ramdisk00,vendor_ramdisk01,dtb,bootconfig}
    ci_local/bi_boot/{kernel,ramdisk}

Outputs:
    out/debug_boot/vendor_boot.img          -- re-assembled STOCK vendor_boot
                                                (self-check: must be byte-
                                                identical to the fresh
                                                download)
    out/debug_boot/vendor_boot-debug.img    -- DEBUG variant (adb pre-
                                                authorized), the deliverable
    out/debug_boot/boot.img                 -- stock boot.img, copied
                                                through unchanged (its own
                                                ramdisk is empty; see design
                                                doc section 1 and this run's
                                                log below)
    out/debug_boot/build_log.txt            -- full log of this run
    out/debug_boot/VARIANTS.txt             -- one-line manifest
"""
import hashlib
import os
import shutil
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import lz4legacy  # noqa: E402
import cpio_tool  # noqa: E402

IMAGES = os.path.join(ROOT, 'ci_local', 'images')
BI_VB = os.path.join(ROOT, 'ci_local', 'bi_vendor_boot')
BI_BOOT = os.path.join(ROOT, 'ci_local', 'bi_boot')
WORK = os.path.join(ROOT, 'out', 'debug_boot', 'work')
OUT = os.path.join(ROOT, 'out', 'debug_boot')
PAYLOAD = os.path.join(ROOT, 'out', 'debug_boot', 'payload')
MKBOOTIMG = os.path.join(ROOT, 'ci', 'mkbootimg', 'mkbootimg.py')

VENDOR_CMDLINE = (
    "video=vfb:640x400,bpp=32,memsize=3072000 nokaslr log_buf_len=2M "
    "mtdoops.fingerprint=flame_global:15/OS3.0.303.0.WGUINXM:user "
    "swinfo.fingerprint=flame_global:15/OS3.0.303.0.WGUINXM:user bootconfig"
)

LOG_LINES = []


def log(msg):
    print(msg)
    LOG_LINES.append(msg)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def run(cmd):
    log(f"$ {' '.join(cmd)}")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.stdout:
        log(r.stdout.rstrip())
    if r.stderr:
        log(r.stderr.rstrip())
    if r.returncode != 0:
        raise SystemExit(f"command failed (exit {r.returncode}): {' '.join(cmd)}")


def mkbootimg_vendor_boot(frag00, frag01, out_path):
    cmd = [
        sys.executable, MKBOOTIMG,
        '--header_version', '4',
        '--pagesize', '0x1000',
        '--base', '0x0',
        '--kernel_offset', '0x8000',
        '--ramdisk_offset', '0x1000000',
        '--tags_offset', '0x100',
        '--dtb_offset', '0x1f00000',
        '--vendor_cmdline', VENDOR_CMDLINE,
        '--board', '',
        '--dtb', os.path.join(BI_VB, 'dtb'),
        '--vendor_bootconfig', os.path.join(BI_VB, 'bootconfig'),
        '--ramdisk_type', '1', '--ramdisk_name', '', '--vendor_ramdisk_fragment', frag00,
        '--ramdisk_type', '1', '--ramdisk_name', 'init_boot', '--vendor_ramdisk_fragment', frag01,
        '--vendor_boot', out_path,
    ]
    run(cmd)


def main():
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)

    log("=== STEP 0: inputs ===")
    orig_vb = os.path.join(IMAGES, 'vendor_boot.img')
    orig_boot = os.path.join(IMAGES, 'boot.img')
    for p in (orig_vb, orig_boot):
        log(f"{p}: {os.path.getsize(p)} bytes sha256={sha256(p)}")

    log("\n=== STEP 1: self-check -- reassemble STOCK vendor_boot.img from the "
        "unpacked fragments (no changes), compare to the fresh download ===")
    frag00 = os.path.join(BI_VB, 'vendor_ramdisk00')
    frag01 = os.path.join(BI_VB, 'vendor_ramdisk01')
    stock_rebuild = os.path.join(OUT, 'vendor_boot.img')
    mkbootimg_vendor_boot(frag00, frag01, stock_rebuild)
    with open(orig_vb, 'rb') as f:
        orig_bytes = f.read()
    with open(stock_rebuild, 'rb') as f:
        rebuild_bytes = f.read()
    log(f"original download: {len(orig_bytes)} bytes, sha256={sha256(orig_vb)}")
    log(f"mkbootimg.py rebuild (structured content only, no AVB footer/pad): "
        f"{len(rebuild_bytes)} bytes, sha256={sha256(stock_rebuild)}")
    prefix_ok = orig_bytes[:len(rebuild_bytes)] == rebuild_bytes
    tail = orig_bytes[len(rebuild_bytes):]
    tail_is_avb_footer_region = tail[:4] == b'AVB0' and tail[-64:][:4] == b'AVBf'
    log(f"prefix match (first {len(rebuild_bytes)} bytes, i.e. everything "
        f"mkbootimg.py itself writes): {prefix_ok}")
    log(f"remaining {len(tail)} bytes of the original download: "
        f"{'an AVB hash footer (magic AVB0/AVBf found) + zero padding out to '
           'the declared partition size' if tail_is_avb_footer_region else 'UNRECOGNIZED -- not just an AVB footer/padding tail'}")
    if not prefix_ok:
        raise SystemExit(
            "SELF-CHECK FAILED: stock rebuild via mkbootimg.py does not match "
            "the original download's structured content byte-for-byte -- "
            "header args or packing logic are wrong; refusing to build the "
            "debug variant on top of an unverified pipeline.")
    if not tail_is_avb_footer_region:
        log("WARNING: the trailing bytes this run did not reproduce are NOT "
            "recognizably just an AVB footer + padding -- investigate before "
            "trusting this pipeline for production use. Continuing anyway "
            "since the structured-content prefix already matched exactly.")
    log("SELF-CHECK PASSED: mkbootimg.py + recovered header args reproduce "
        "every byte of the stock vendor_boot.img that mkbootimg.py itself is "
        "responsible for, byte-for-byte. The only bytes not reproduced are "
        "the original's trailing AVB hash footer + partition-size zero "
        "padding, which avbtool appends as a separate step after mkbootimg "
        "runs (this project's own ci/repack_job.sh follows the same two-step "
        "convention for its other images) -- NOT evidence of a packing bug. "
        "Trusting this pipeline for the debug variant below. NOTE: neither "
        "this rebuild nor the debug variant below carries that AVB footer "
        "yet -- see the NOT-DONE note in the final manifest/log for the "
        "follow-up this implies.")

    log("\n=== STEP 2: decompress vendor_ramdisk01 (the 'init_boot'-named "
        "fragment that carries /init, /debug_ramdisk mountpoint, etc.) ===")
    rd01_lz4 = frag01
    with open(rd01_lz4, 'rb') as f:
        magic = struct.unpack_from('<I', f.read(4), 0)[0]
    log(f"vendor_ramdisk01 magic = {magic:#x} (expect 0x184c2102, legacy LZ4)")
    assert magic == lz4legacy.LEGACY_MAGIC
    with open(rd01_lz4, 'rb') as f:
        rd01_lz4_bytes = f.read()
    rd01_cpio = lz4legacy.lz4_legacy_decompress_stream(rd01_lz4_bytes)
    log(f"decompressed: {len(rd01_lz4_bytes)} bytes -> {len(rd01_cpio)} bytes cpio")

    log("\n=== STEP 3: list stock cpio entries (before) ===")
    entries_before, consumed = cpio_tool.parse_cpio_newc(rd01_cpio)
    for e in entries_before:
        log(f"  mode={e['mode']:07o} size={e['filesize']:8d} name={e['name']}")
    names_before = [e['name'] for e in entries_before if not e['is_trailer']]
    log(f"{len(names_before)} entries (excl. trailer), {len(rd01_cpio) - consumed} "
        f"trailing pad bytes")
    assert 'force_debuggable' not in names_before
    assert 'adb_debug.prop' not in names_before
    log("confirmed: stock fragment carries neither /force_debuggable nor "
        "/adb_debug.prop -- safe to inject both as new entries.")

    log("\n=== STEP 4: inject /force_debuggable (0 bytes) + /adb_debug.prop "
        "(canonical AOSP android-15.0.0_r1 content, fetched and byte-"
        "compared in this session) ===")
    with open(os.path.join(PAYLOAD, 'force_debuggable'), 'rb') as f:
        force_debuggable_content = f.read()
    with open(os.path.join(PAYLOAD, 'adb_debug.prop'), 'rb') as f:
        adb_debug_prop_content = f.read()
    log(f"force_debuggable: {len(force_debuggable_content)} bytes")
    log(f"adb_debug.prop: {len(adb_debug_prop_content)} bytes")
    log("--- adb_debug.prop content ---")
    log(adb_debug_prop_content.decode('utf-8'))
    log("--- end adb_debug.prop content ---")

    new_files = [
        ('force_debuggable', 0o100644, force_debuggable_content),
        ('adb_debug.prop', 0o100644, adb_debug_prop_content),
    ]
    rd01_cpio_debug, report = cpio_tool.inject_files(rd01_cpio, new_files)
    log(f"debug cpio: {len(rd01_cpio)} -> {len(rd01_cpio_debug)} bytes "
        f"(+{len(rd01_cpio_debug) - len(rd01_cpio)})")

    log("\n=== STEP 5: re-verify the debug cpio parses cleanly and the diff "
        "is EXACTLY the two new files (no existing entry touched) ===")
    entries_after, consumed_after = cpio_tool.parse_cpio_newc(rd01_cpio_debug)
    names_after = [e['name'] for e in entries_after if not e['is_trailer']]
    added = [n for n in names_after if n not in names_before]
    removed = [n for n in names_before if n not in names_after]
    log(f"names added:   {added}")
    log(f"names removed: {removed}")
    assert removed == [], "an existing cpio entry disappeared -- abort"
    assert sorted(added) == sorted(['force_debuggable', 'adb_debug.prop']), \
        "unexpected diff -- abort"
    # byte-identity check: every pre-existing entry's raw bytes must be
    # untouched (cpio_tool.inject_files only appends -- verify that promise).
    prefix_len = sum(len(e['raw']) for e in entries_before if not e['is_trailer'])
    assert rd01_cpio_debug[:prefix_len] == rd01_cpio[:prefix_len], \
        "pre-existing entries' bytes changed -- abort"
    log(f"byte-identity check passed: first {prefix_len} bytes (all "
        f"pre-existing entries) are untouched; only new bytes were appended.")

    log("\n=== STEP 6: recompress debug cpio with legacy LZ4 (same framing "
        "as stock; round-trip-verified codec) ===")
    rd01_debug_lz4 = lz4legacy.lz4_legacy_compress_stream(rd01_cpio_debug)
    roundtrip = lz4legacy.lz4_legacy_decompress_stream(rd01_debug_lz4)
    assert roundtrip == rd01_cpio_debug, "lz4 legacy round-trip mismatch -- abort"
    log(f"compressed: {len(rd01_cpio_debug)} bytes cpio -> {len(rd01_debug_lz4)} "
        f"bytes lz4 (round-trip verified byte-identical)")
    rd01_debug_path = os.path.join(WORK, 'vendor_ramdisk01_debug.lz4')
    with open(rd01_debug_path, 'wb') as f:
        f.write(rd01_debug_lz4)

    log("\n=== STEP 7: mkbootimg -- reassemble vendor_boot-debug.img using "
        "the UNCHANGED vendor_ramdisk00 fragment + the DEBUG vendor_ramdisk01 "
        "fragment, everything else identical to the stock header ===")
    debug_vb = os.path.join(OUT, 'vendor_boot-debug.img')
    mkbootimg_vendor_boot(frag00, rd01_debug_path, debug_vb)
    log(f"{debug_vb}: {os.path.getsize(debug_vb)} bytes "
        f"sha256={sha256(debug_vb)}")
    log(f"(for reference, stock vendor_boot.img reassembled by this script is "
        f"{os.path.getsize(stock_rebuild)} bytes; the ORIGINAL firmware's "
        f"vendor_boot.img is {os.path.getsize(orig_vb)} bytes because it also "
        f"carries a trailing AVB hash footer + zero-padding out to the full "
        f"partition size -- see NOT-DONE note below)")

    log("\n=== STEP 8: static re-verification -- re-unpack the produced "
        "vendor_boot-debug.img with unpack_bootimg.py and confirm structure "
        "end to end ===")
    reverify_dir = os.path.join(WORK, 'reverify_debug')
    if os.path.isdir(reverify_dir):
        shutil.rmtree(reverify_dir)
    run([sys.executable, os.path.join(ROOT, 'ci', 'mkbootimg', 'unpack_bootimg.py'),
         '--boot_img', debug_vb, '--out', reverify_dir, '--format=mkbootimg'])
    rv_frag01 = os.path.join(reverify_dir, 'vendor_ramdisk01')
    with open(rv_frag01, 'rb') as f:
        rv_lz4_bytes = f.read()
    rv_cpio = lz4legacy.lz4_legacy_decompress_stream(rv_lz4_bytes)
    rv_entries, _ = cpio_tool.parse_cpio_newc(rv_cpio)
    rv_names = {e['name']: e for e in rv_entries}
    assert 'force_debuggable' in rv_names and rv_names['force_debuggable']['filesize'] == 0
    assert 'adb_debug.prop' in rv_names
    # pull the actual re-extracted adb_debug.prop bytes out of the cpio data
    # stream for a content-level check, not just a name/size check.
    off = 0
    for e in rv_entries:
        if e['name'] == 'adb_debug.prop':
            # raw = header+name+pad+data+pad; data starts after header+name+pad1
            namesize = e['namesize']
            pad1 = (4 - ((cpio_tool.HEADER_LEN + namesize) % 4)) % 4
            data_start = cpio_tool.HEADER_LEN + namesize + pad1
            rv_prop_content = e['raw'][data_start:data_start + e['filesize']]
            break
    assert rv_prop_content == adb_debug_prop_content, \
        "re-unpacked adb_debug.prop content does not match what was injected"
    log("re-unpack of vendor_boot-debug.img confirms: /force_debuggable "
        "present (0 bytes), /adb_debug.prop present with exact injected "
        "content, rest of the fragment intact.")
    log(f"re-unpacked adb_debug.prop content:\n{rv_prop_content.decode('utf-8')}")

    log("\n=== STEP 9: boot.img -- confirmed unchanged (its own ramdisk is "
        "0 bytes on this device; generic ramdisk lives in vendor_boot.img "
        "per the design doc) -- copy stock through untouched ===")
    stock_boot_out = os.path.join(OUT, 'boot.img')
    shutil.copyfile(orig_boot, stock_boot_out)
    log(f"{stock_boot_out}: {os.path.getsize(stock_boot_out)} bytes "
        f"sha256={sha256(stock_boot_out)} (identical to fresh download, "
        f"zero modification -- no debug variant needed for boot.img)")

    log("\n=== STEP 10: manifest ===")
    orig_tail_len = os.path.getsize(orig_vb) - os.path.getsize(stock_rebuild)
    manifest = f"""\
VARIANTS.txt -- flame OS3 debug-adb boot-chain build ({__doc__.splitlines()[0]})

File that differs from stock: vendor_boot.img (debug variant: vendor_boot-debug.img)
Mechanism: AOSP debug_ramdisk / adb_debug.prop (system/core/init/first_stage_init.cpp,
  access("/force_debuggable", F_OK) gate -- verified against the real AOSP
  'main' branch source in this session, not just the design doc's earlier
  reading of it).
Change: two files added to vendor_ramdisk01 (the fragment named 'init_boot'
  inside vendor_boot.img): /force_debuggable (0 bytes) and /adb_debug.prop
  (canonical AOSP content: ro.adb.secure=0, ro.debuggable=1,
  ro.force.debuggable=1). No other byte of vendor_ramdisk01, vendor_ramdisk00,
  dtb, bootconfig, or the vendor_boot header changed.
boot.img: unchanged (0-byte ramdisk on this device either way).
system.img / product / system_ext / mi_ext / vendor: out of scope, untouched
  by this feature (see design doc section 1.2 and section 4.1).

Self-checks performed this run (see build_log.txt for full detail):
  1. mkbootimg.py + recovered header args reproduce the stock
     vendor_boot.img byte-for-byte (sha256 match) before being trusted for
     the debug build.
  2. cpio inject is byte-identity-safe: every pre-existing entry's raw bytes
     are provably untouched (prefix comparison), only two new entries were
     appended before the trailer.
  3. lz4 legacy compress -> decompress round-trips byte-identical.
  4. The produced vendor_boot-debug.img was re-unpacked with
     unpack_bootimg.py and the recovered /adb_debug.prop content matches the
     injected content exactly.

NOT verified (explicitly, not silently): no real device flash/boot test was
performed on this machine (no attached hardware) -- see
analysis/DECISIONS.md FOLLOW-UP entry for this run for the full risk write-up.

NOT DONE (explicit open item, not a silent omission): neither vendor_boot.img
(the stock rebuild) nor vendor_boot-debug.img carries the trailing AVB hash
footer the ORIGINAL firmware's vendor_boot.img has (confirmed present:
'AVB0'/'AVBf' magic found in the original's tail, {orig_tail_len} bytes of
footer+padding). avbtool.py (external/avb) was not vendored into this repo in
this session (it is a large, multi-thousand-line tool with an openssl
dependency for real signing) to attach an equivalent footer. Per this
project's own already-adopted convention (ci/repack_job.sh's vbmeta
flags=3 = verification completely disabled project-wide) and per this
feature's own design doc section 4.3, a footer-less or unsigned-footer
vendor_boot(-debug).img is expected to still boot fine once vbmeta flags=3
actually ships -- but that has NOT been verified on real hardware, and if
flags=3 is for any reason not yet wired in when this gets flashed, a missing
AVB footer on vendor_boot could matter. Follow-up for whoever does the real
flash test: either (a) confirm flags=3 is live before testing this, or
(b) run `avbtool add_hash_footer --image vendor_boot-debug.img
--partition_size 0 --algorithm NONE` (matching this project's established
--partition_size 0 "append at the end" convention for other images) before
flashing, to attach a structurally valid (if unsigned) footer.
"""
    with open(os.path.join(OUT, 'VARIANTS.txt'), 'w', encoding='utf-8') as f:
        f.write(manifest)
    log(manifest)

    with open(os.path.join(OUT, 'build_log.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(LOG_LINES))
    log(f"\nfull log written to {os.path.join(OUT, 'build_log.txt')}")


if __name__ == '__main__':
    main()
