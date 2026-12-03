import os, re, collections
J = r"C:\Users\mujica\flame-lab\jadx_src"
def scan(label, pat, skip=("/R.java",), maxfiles=18, show=2, own_only=None):
    base = os.path.join(J, label, "sources"); rg = re.compile(pat)
    cnt = collections.Counter(); first = {}
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.endswith(".java") or f == "R.java": continue
            p = os.path.join(dp, f); rel = os.path.relpath(p, base).replace("\\", "/")
            if own_only and not rel.startswith(own_only): continue
            try: L = open(p, encoding="utf-8", errors="replace").read().split("\n")
            except Exception: continue
            for i, l in enumerate(L):
                if rg.search(l):
                    cnt[rel] += 1
                    first.setdefault(rel, []).append((i + 1, l.strip()[:170]))
    print(f"--- {label} /{pat}/ files={len(cnt)}")
    for rel, n in cnt.most_common(maxfiles):
        print(f"  {n:3d} {rel}")
        for ln, t in first[rel][:show]: print(f"        {ln}: {t}")
B = "com.miui.backup"
print("top-level packages in backup:")
base = os.path.join(J, B, "sources")
tops = collections.Counter()
for dp, dn, fn in os.walk(base):
    for f in fn:
        if f.endswith(".java"):
            rel = os.path.relpath(os.path.join(dp, f), base).replace("\\", "/").split("/")
            tops["/".join(rel[:2])] += 1
print(tops.most_common(18))
scan(B, r"HttpURLConnection|OkHttp|okhttp3\.|URL\(|openConnection|HttpClient|Retrofit|SimpleRequest|HttpsURLConnection", own_only="com/miui")
scan(B, r"OneTrack|onetrack|MiStat|mistat|Firebase|Analytics\b|Crashlytics|Sentry|umeng|getui", own_only="com/miui")
scan(B, r"ServerSocket|new Socket\(|WifiP2p|NsdManager|MulticastSocket|DatagramSocket|WifiManager", own_only="com/miui", maxfiles=10)
