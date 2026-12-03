import os, re, glob
S = r"C:\Users\mujica\flame-lab\binstr_out\s"
NET = re.compile(r"^(socket|connect|getaddrinfo|gethostbyname\w*|SSL_\w+|curl_\w+|sendto|sendmsg|recvfrom|recvmsg|bind|listen|accept\w*|inet_pton|inet_ntop|android_getaddrinfofornet\w*|android_getaddrinfofornetcontext|res_\w+|__res_\w+)$")
for f in sorted(glob.glob(os.path.join(S, "*.info.txt"))):
    n = os.path.basename(f)[:-9]
    info = open(f, encoding="utf-8", errors="replace").read()
    imps = sorted({re.sub(r"@.*", "", l.strip()) for l in info.split("--- imported dynsyms (undefined)")[-1].split("\n") if l.strip()})
    net = [i for i in imps if NET.match(i)]
    libs = re.findall(r"Shared library: \[([^\]]+)\]", info)
    print(f"{n:42s} imports={len(imps):3d} network-ish={net} libs={libs}")
# the two domain strings in mcd with context: strings right around them
st = open(os.path.join(S, "system_ext_bin_mcd.strings.txt"), encoding="utf-8", errors="replace").read().split("\n")
for i, s in enumerate(st):
    if "mid.sys" in s:
        print("\nmcd strings around", s, "->", [x for x in st[max(0, i - 6):i + 7]])
        break
