import os, re, glob
S = r"C:\Users\mujica\flame-lab\binstr_out\s"
NET_IMPORT = re.compile(r"^(socket|connect|getaddrinfo|gethostbyname|SSL_|curl_|send|sendto|sendmsg|recvfrom|bind|listen|accept|inet_pton|inet_ntop|getsockopt|setsockopt)$|res_|ares_|X509|TLS", re.I)
print("per binary: size of strings | NEEDED libs (network/crypto/binder/misight) | network-ish IMPORTS | URL-like or host-like strings")
for f in sorted(glob.glob(os.path.join(S, "*.info.txt"))):
    n = os.path.basename(f)[:-9]
    info = open(f, encoding="utf-8", errors="replace").read()
    libs = re.findall(r"\[(lib[^\]]+)\]", info)
    imps = [l.strip() for l in info.split("--- imported dynsyms (undefined)")[-1].split("\n") if l.strip()]
    net = sorted({i for i in imps if NET_IMPORT.search(i)})[:12]
    st = open(f.replace(".info.txt", ".strings.txt"), encoding="utf-8", errors="replace").read().split("\n")
    urls = sorted({s for s in st if re.search(r"https?://|\.(com|net|cn|org|io)(/|$|:)|^[a-z0-9\-]+\.[a-z0-9\-]+\.(com|net|cn)\b", s)})[:6]
    keys = sorted({s.strip()[:60] for s in st if re.search(r"upload|report|cloud|http|server|fds|miui\.com|xiaomi\.com|mi\.com|socket", s, re.I)})[:10]
    interesting = [l for l in libs if re.search(r"ssl|crypto|curl|net|resolv|cares|misight|millet|mqs|binder_ndk|hidl|mi|cutils", l)]
    print(f"\n## {n}  ({len(st)} strings)\n   libs: {interesting[:10]}\n   network imports: {net}\n   url/host strings: {urls}\n   report/upload/cloud strings: {keys}")
