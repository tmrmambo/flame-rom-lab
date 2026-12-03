import os, json, hashlib, urllib.request
R = r"C:\Users\mujica\flame-lab"; T = os.path.join(R, "tools"); os.makedirs(os.path.join(T, "apktool"), exist_ok=True)
H = {"User-Agent": "flame-lab-setup/1.0"}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=120).read()
rel = json.loads(get("https://api.github.com/repos/iBotPeaches/Apktool/releases/latest"))
print("apktool", rel["tag_name"])
for a in rel["assets"]:
    print("  ", a["name"], a["size"], a.get("digest"))
a = [x for x in rel["assets"] if x["name"].endswith(".jar")][0]
b = get(a["browser_download_url"])
sha = hashlib.sha256(b).hexdigest()
if a.get("digest"):
    assert a["digest"].split(":")[-1].lower() == sha, "apktool sha256 mismatch"
    print("sha256 matches GitHub digest")
open(os.path.join(T, "apktool", "apktool.jar"), "wb").write(b)
print("saved", len(b), "sha256", sha)
