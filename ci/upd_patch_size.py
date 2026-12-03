import os, re
p = r"C:\Users\mujica\flame-lab\ci\patch_apk.py"
s = open(p, encoding="utf-8").read()
a = s.index("    zi = zipfile.ZipFile(apk_in)")
b = s.index("    v = run([JAVA")
new_block = '''    zi = zipfile.ZipFile(apk_in)
    target = None
    if "--match-size" in sys.argv: target = int(sys.argv[sys.argv.index("--match-size") + 1])
    PADNAME = "META-INF/flame_pad.bin"

    def build(pad):
        unsigned = os.path.join(work, "unsigned.apk")
        with zipfile.ZipFile(unsigned, "w") as zo:
            for info in zi.infolist():
                nm = info.filename
                if nm.startswith("META-INF/") and re.search(r"\\.(SF|RSA|DSA|EC)$|MANIFEST\\.MF$", nm): continue
                data = newdex.get(nm, None)
                if data is None: data = zi.read(info)
                ni = zipfile.ZipInfo(nm, date_time=info.date_time); ni.compress_type = info.compress_type; ni.external_attr = info.external_attr
                zo.writestr(ni, data)
            if pad > 0:   # last entry: zero filler so the signed file has exactly the original byte size
                pi = zipfile.ZipInfo(PADNAME, date_time=(2009, 1, 1, 0, 0, 0)); pi.compress_type = zipfile.ZIP_STORED
                zo.writestr(pi, bytes(pad))
        aligned = os.path.join(work, "aligned.apk")
        if os.path.exists(aligned): os.remove(aligned)
        run([os.path.join(BT, "zipalign.exe"), "-p", "-f", "4", unsigned, aligned])
        if os.path.exists(apk_out): os.remove(apk_out)
        run([JAVA, "-jar", os.path.join(BT, "lib", "apksigner.jar"), "sign", "--key", KEY, "--cert", CERT, "--v1-signing-enabled", "false",
             "--v2-signing-enabled", "true", "--v3-signing-enabled", "true", "--out", apk_out, aligned])
        return os.path.getsize(apk_out)

    print("original entries:", len(zi.infolist()), "| replaced dex:", sorted(newdex), flush=True)
    size = build(0)
    print("signed size without filler:", size, flush=True)
    if target is not None:
        if size > target: raise SystemExit(f"patched APK ({size}) is larger than the target size ({target})")
        pad = target - size - (30 + len(PADNAME) + 46 + len(PADNAME))
        for it in range(8):
            if pad < 1: raise SystemExit("filler would be empty")
            size = build(pad); print(f"  exact-size pass {it}: filler {pad} -> {size} (target {target})", flush=True)
            if size == target: break
            pad += target - size
        if size != target: raise SystemExit("could not reach the exact size")
'''
s = s[:a] + new_block + s[b:]
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("ok", len(s))
