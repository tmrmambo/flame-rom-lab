"""Local toolchain for patching/signing, no admin rights needed. Everything lands in C:\\Users\\mujica\\flame-lab\\tools\\.
 - Temurin JRE 17 (Adoptium API, sha256 verified against the API's own checksum)
 - Android SDK build-tools (Google repository2-3.xml, sha1 verified): apksigner, zipalign
 - smali / baksmali jars (GitHub release, sha256 printed for the record)
"""
import os, sys, json, hashlib, zipfile, urllib.request, xml.etree.ElementTree as ET, shutil
R = r"C:\Users\mujica\flame-lab"; T = os.path.join(R, "tools"); D = os.path.join(R, "dl")
os.makedirs(T, exist_ok=True); os.makedirs(D, exist_ok=True)
UA = {"User-Agent": "flame-lab-setup/1.0"}
def get(url, dest=None, tries=3):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=120) as r:
                if dest is None: return r.read()
                h256 = hashlib.sha256(); h1 = hashlib.sha1(); n = 0
                with open(dest, "wb") as f:
                    while True:
                        b = r.read(1 << 20)
                        if not b: break
                        f.write(b); h256.update(b); h1.update(b); n += len(b)
                return n, h256.hexdigest(), h1.hexdigest()
        except Exception as e:
            print("   retry", k + 1, type(e).__name__, str(e)[:100], flush=True)
    raise SystemExit("download failed: " + url)
# ---- 1 JRE
jre_dir = os.path.join(T, "jre17")
if not os.path.exists(os.path.join(jre_dir, "bin", "java.exe")):
    print("JRE: query Adoptium", flush=True)
    meta = json.loads(get("https://api.adoptium.net/v3/assets/latest/17/hotspot?architecture=x64&image_type=jre&os=windows&vendor=eclipse"))
    pkg = [m for m in meta if m["binary"]["package"]["name"].endswith(".zip")][0]["binary"]["package"]
    print("  ", pkg["name"], pkg["size"], flush=True)
    z = os.path.join(D, pkg["name"]); n, s256, s1 = get(pkg["link"], z)
    assert s256.lower() == pkg["checksum"].lower(), "JRE sha256 mismatch"
    print("   sha256 ok", s256, flush=True)
    tmp = os.path.join(T, "_jre_tmp"); shutil.rmtree(tmp, ignore_errors=True)
    zipfile.ZipFile(z).extractall(tmp)
    top = [x for x in os.listdir(tmp)][0]
    shutil.rmtree(jre_dir, ignore_errors=True); shutil.move(os.path.join(tmp, top), jre_dir); shutil.rmtree(tmp, ignore_errors=True)
print("JRE ready:", os.path.exists(os.path.join(jre_dir, "bin", "java.exe")), flush=True)
# ---- 2 build-tools
bt_dir = os.path.join(T, "build-tools")
if not os.path.exists(os.path.join(bt_dir, "lib", "apksigner.jar")):
    print("build-tools: read repository index", flush=True)
    idx = get("https://dl.google.com/android/repository/repository2-3.xml")
    root = ET.fromstring(idx)
    best = None
    for rp in root.iter("remotePackage"):
        p = rp.get("path", "")
        if not p.startswith("build-tools;") or any(x in p for x in ("rc", "beta", "alpha")): continue
        ch = rp.find("channelRef")
        if ch is None or ch.get("ref") != "channel-0": continue
        ver = tuple(int(x) for x in p.split(";")[1].split(".") if x.isdigit())
        for a in rp.iter("archive"):
            osn = a.find("host-os")
            if osn is not None and osn.text == "windows":
                c = a.find("complete")
                cand = (ver, c.find("url").text, c.find("checksum").text, int(c.find("size").text))
                if best is None or cand[0] > best[0]: best = cand
    ver, url, sha1, size = best
    print("  build-tools", ver, url, size, flush=True)
    z = os.path.join(D, url); n, s256, s1 = get("https://dl.google.com/android/repository/" + url, z)
    assert s1.lower() == sha1.lower(), "build-tools sha1 mismatch"
    print("   sha1 ok", s1, flush=True)
    tmp = os.path.join(T, "_bt_tmp"); shutil.rmtree(tmp, ignore_errors=True)
    zipfile.ZipFile(z).extractall(tmp)
    top = [x for x in os.listdir(tmp)][0]
    shutil.rmtree(bt_dir, ignore_errors=True); shutil.move(os.path.join(tmp, top), bt_dir); shutil.rmtree(tmp, ignore_errors=True)
print("build-tools ready:", os.path.exists(os.path.join(bt_dir, "lib", "apksigner.jar")), os.path.exists(os.path.join(bt_dir, "zipalign.exe")), flush=True)
# ---- 3 smali / baksmali (newest release with both jars)
sm = os.path.join(T, "smali")
os.makedirs(sm, exist_ok=True)
if not (os.path.exists(os.path.join(sm, "smali.jar")) and os.path.exists(os.path.join(sm, "baksmali.jar"))):
    rel = json.loads(get("https://api.github.com/repos/google/smali/releases/latest"))
    print("smali release:", rel["tag_name"], [a["name"] for a in rel["assets"]], flush=True)
    for a in rel["assets"]:
        nm = a["name"]
        if nm.startswith(("smali-", "baksmali-")) and nm.endswith(".jar") and "fat" not in nm.lower() or nm.endswith("-fat.jar"):
            pass
    for want in ("baksmali", "smali"):
        cand = [a for a in rel["assets"] if a["name"].endswith(".jar") and a["name"].startswith(want + "-") and "sources" not in a["name"] and "javadoc" not in a["name"]]
        if not cand: print("  no", want, "asset in release"); continue
        a = sorted(cand, key=lambda x: ("fat" not in x["name"], x["name"]))[0]
        n, s256, s1 = get(a["browser_download_url"], os.path.join(sm, want + ".jar"))
        print("  ", a["name"], n, "sha256", s256, flush=True)
print("smali ready:", os.listdir(sm), flush=True)
print("DONE")
