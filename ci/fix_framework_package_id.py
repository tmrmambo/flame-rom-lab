#!/usr/bin/env python3
"""fix_framework_package_id.py <src_framework.apk> <dst_framework.apk> <new_package_id>
Some OEM "resource-augmentation" framework APKs (e.g. MIUI's framework-ext-res.apk) self-declare a
different package id inside their own resources.arsc than the id a target app's compiled manifest/resources
actually expects at decode/link time on THIS firmware (apktool/aapt2 match purely on that baked-in id, not
on filename). Confirmed real case: framework-ext-res.apk (system_ext/framework/framework-ext-res/) is
package "android.miui", self-declared id 0x11 (17), while com.miui.notes's manifest expects it mounted at
id 0x12 (18) -- apktool's `if` always files it under id 17 regardless of install flags, so Notes can never
decode/rebuild against it unmodified.

This rewrites just the 4-byte `id` field of the (single) ResTable_package chunk inside resources.arsc and
repacks the APK with everything else byte-identical. Install the output with:
    java -jar tools\\apktool\\apktool.jar if <dst.apk>
so apktool caches it under the new id (apktool's local "<id>.apk" framework cache name is derived from
the SAME baked-in field this script edits).
"""
import sys, os, zipfile, struct


def patch_package_id(src_apk, dst_apk, new_id):
    zin = zipfile.ZipFile(src_apk)
    arsc = zin.read("resources.arsc")

    rtype, rhdrsize, rsize = struct.unpack_from("<HHI", arsc, 0)
    if rtype != 0x0002:
        raise SystemExit(f"not a resources.arsc root chunk: type={rtype:#x}")
    package_count = struct.unpack_from("<I", arsc, 8)[0]

    cursor = rhdrsize
    sp_type, sp_hdrsize, sp_size = struct.unpack_from("<HHI", arsc, cursor)
    if sp_type != 0x0001:
        raise SystemExit(f"expected string pool at {cursor}, got type={sp_type:#x}")
    cursor += sp_size

    packages = []
    for i in range(package_count):
        ptype, phdrsize, psize = struct.unpack_from("<HHI", arsc, cursor)
        if ptype != 0x0200:
            raise SystemExit(f"expected package chunk #{i} at {cursor}, got type={ptype:#x}")
        pkg_id = struct.unpack_from("<I", arsc, cursor + 8)[0]
        name = arsc[cursor + 12: cursor + 12 + 256].decode("utf-16-le").split("\x00", 1)[0]
        packages.append((cursor, psize, pkg_id, name))
        cursor += psize

    if len(packages) != 1:
        raise SystemExit(f"expected exactly one package, found {len(packages)}: {[p[3] for p in packages]}")
    off, psize, pkg_id, name = packages[0]
    print(f"package {name!r}: current id={pkg_id:#x} -> new id={new_id:#x}")

    patched = bytearray(arsc)
    struct.pack_into("<I", patched, off + 8, new_id)
    patched = bytes(patched)

    with zipfile.ZipFile(dst_apk, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "resources.arsc":
                data = patched
            zi = zipfile.ZipInfo(item.filename, date_time=item.date_time)
            zi.compress_type = item.compress_type
            zi.external_attr = item.external_attr
            zout.writestr(zi, data)
    print("wrote", dst_apk, os.path.getsize(dst_apk))
    return dst_apk


if __name__ == "__main__":
    src, dst, new_id = sys.argv[1], sys.argv[2], int(sys.argv[3], 0)
    patch_package_id(src, dst, new_id)
