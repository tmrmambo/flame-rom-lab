#!/usr/bin/env bash
# Runs AFTER jadx_job.sh in the same CI job (the firmware is still mounted under /mnt/lab).
# Lists the classes of every dex in selected APKs so we can see where an app's own classes are
# (the jadx output of MIUIThemeManagerGlobal lacked com.android.thememanager.*).
set -uo pipefail
HERE="$PWD"; OUT="$HERE/dexlist_out"; mkdir -p "$OUT"
cat > "$HERE/dexlist.py" <<'PY'
import sys, zipfile, struct, collections, os
out = sys.argv[1]
targets = {
 "thememanager": "/mnt/lab/product/app/MIUIThemeManagerGlobal/MIUIThemeManagerGlobal.apk",
 "systemui_plugin": "/mnt/lab/product/app/MIUISystemUIPlugin/MIUISystemUIPlugin.apk",
}
def uleb(b, o):
    r = 0; s = 0
    while True:
        x = b[o]; o += 1; r |= (x & 0x7f) << s; s += 7
        if not x & 0x80: return r, o
def classes(b):
    soff = struct.unpack_from("<I", b, 0x3C)[0]
    toff = struct.unpack_from("<I", b, 0x44)[0]
    csz = struct.unpack_from("<I", b, 0x60)[0]
    coff = struct.unpack_from("<I", b, 0x64)[0]
    def s(i):
        o = struct.unpack_from("<I", b, soff + 4 * i)[0]; _, o = uleb(b, o)
        e = b.index(b"\0", o); return b[o:e].decode("utf-8", "replace")
    res = []
    for i in range(csz):
        cidx = struct.unpack_from("<I", b, coff + 32 * i)[0]
        res.append(s(struct.unpack_from("<I", b, toff + 4 * cidx)[0]))
    return res
for name, path in targets.items():
    if not os.path.exists(path):
        print("MISSING", path); continue
    z = zipfile.ZipFile(path); allc = {}
    for n in sorted(x for x in z.namelist() if x.startswith("classes") and x.endswith(".dex")):
        try: allc[n] = classes(z.read(n))
        except Exception as e: print("ERR", name, n, e); allc[n] = []
    with open(os.path.join(out, name + "_classes.txt"), "w") as f:
        for n, cl in allc.items():
            for c in cl: f.write(n + "\t" + c + "\n")
    print("== " + name + ": " + ", ".join(n + "=" + str(len(c)) for n, c in allc.items()))
    own = collections.Counter()
    for n, cl in allc.items():
        for c in cl:
            if c.startswith("Lcom/android/thememanager/"): own[n] += 1
    print("   Lcom/android/thememanager/* per dex:", dict(own))
    tops = collections.Counter(c.split("/")[0] + "/" + (c.split("/")[1] if "/" in c else "") for cl in allc.values() for c in cl)
    print("   top prefixes:", tops.most_common(12))
PY
sudo python3 "$HERE/dexlist.py" "$OUT" 2>&1 | tee "$OUT/log.txt"
sudo chown -R "$(id -u):$(id -g)" "$OUT" 2>/dev/null
tar -czf "$HERE/dexlist_out.tar.gz" -C "$HERE" dexlist_out && ls -l "$HERE/dexlist_out.tar.gz"
