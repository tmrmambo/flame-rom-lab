import os, re
J = r"C:\Users\mujica\flame-lab\jadx_src\com.android.htmlviewer\sources"
def find(name, contains=None):
    for dp, dn, fn in os.walk(J):
        if name in fn:
            p = os.path.join(dp, name)
            if contains is None or contains in p.replace("\\", "/"): return p
def show(p, a, b, title=None):
    L = open(p, encoding="utf-8", errors="replace").read().split("\n")
    print(f"----- {os.path.relpath(p, J).replace(chr(92), '/')} {a}-{min(b, len(L))} of {len(L)}")
    for i in range(a - 1, min(b, len(L))): print(f"{i+1}: {L[i].rstrip()[:185]}")
pass
show(find("Connection.java"), 173, 200); show(find("Connection.java"), 304, 360)
p = find("PushManager.java"); show(p, 1, 80)
u = find("Utils.java", "cloud/util")
L = open(u, encoding="utf-8", errors="replace").read().split("\n")
for i, l in enumerate(L):
    if re.search(r"static .*(checkAndExecCloudJobTask|isCloudProcess|isConnected)\(", l): print(f"Utils.java:{i+1}: {l.strip()[:150]}")
print("\n=== callers of DownloadUtil.accessInternetByPost / Connection.requestJSON / requestString / HttpClientUtils.postRequest")
rg = re.compile(r"accessInternetByPost\(|\.requestJSON\(|\.requestString\(|HttpClientUtils\.postRequest\(|Connection\.connect\(|reportRollbackDataToServer\(")
for dp, dn, fn in os.walk(J):
    for f in fn:
        if not f.endswith(".java"): continue
        q = os.path.join(dp, f)
        LL = open(q, encoding="utf-8", errors="replace").read().split("\n")
        for i, l in enumerate(LL):
            if rg.search(l) and not re.search(r"^\s*(public|private|protected|static)", l):
                print(f"  {os.path.relpath(q, J).replace(chr(92), '/')}:{i+1}: {l.strip()[:160]}")
