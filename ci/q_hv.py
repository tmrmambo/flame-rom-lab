import os, re
J = r"C:\Users\mujica\flame-lab\jadx_src\com.android.htmlviewer\sources"
def find(name):
    out = []
    for dp, dn, fn in os.walk(J):
        if name in fn: out.append(os.path.join(dp, name))
    return out
def sigs(name, pat=r"^\s*(public|private|protected|static|final|synchronized)[^=;(]*\([^)]*\)\s*(throws [\w., ]+)?\s*\{"):
    for p in find(name):
        L = open(p, encoding="utf-8", errors="replace").read().split("\n")
        print(f"=== {os.path.relpath(p, J).replace(chr(92), '/')}  ({len(L)} lines)")
        for i, l in enumerate(L):
            if re.search(pat, l) and not re.search(r"\b(if|for|while|switch|catch)\b", l.split("(")[0]):
                print(f"   {i+1}: {l.strip()[:170]}")
for n in ("Connection.java", "DownloadUtil.java", "HttpClientUtils.java", "HtmlViewerApplication.java", "JobTask.java", "CloudNetworkUtils.java"):
    sigs(n)
print("\n=== Utils.java around 215-250 (cloud fetch on app start)")
for p in find("Utils.java"):
    if "cloud" in p.replace("\\", "/").lower() or "settings" in p.replace("\\", "/"):
        L = open(p, encoding="utf-8", errors="replace").read().split("\n")
        if len(L) > 230 and any("checkAndExecCloudJobTask" in x for x in L):
            print(os.path.relpath(p, J))
            for i in range(214, min(len(L), 252)): print(f"{i+1}: {L[i].rstrip()[:170]}")
print("\n=== HtmlViewerApplication.onCreate body")
for p in find("HtmlViewerApplication.java"):
    L = open(p, encoding="utf-8", errors="replace").read().split("\n")
    for i in range(40, min(len(L), 100)): print(f"{i+1}: {L[i].rstrip()[:170]}")
