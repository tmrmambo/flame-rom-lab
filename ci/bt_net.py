import os, re, json, collections
R = r"C:\Users\mujica\flame-lab"
base = os.path.join(R, "jadx_src", "com.xiaomi.bluetooth", "sources")
skip = re.compile(r"\\(androidx|kotlin|kotlinx|okhttp3|okio|com\\google|com\\amap|com\\autonavi|com\\bumptech|com\\liulishuo|com\\iqiyi|org\\|io\\)\\")
pats = {
 "ident": re.compile(r"getImei|getDeviceId|getMeid|getSubscriberId|getSimSerialNumber|getLine1Number|Build\.getSerial|Build\.SERIAL|ANDROID_ID|getMacAddress|getAddress\(\)|getOaid|OAID|getAaid|GAID|AdvertisingId|getIccid|getSerialNumber|ro\.serialno|ro\.boot\.serialno|getBluetoothAddress|getHardwareAddress|\"android_id\"|getSecureId|getAndroidId", re.I),
 "loc": re.compile(r"getLastKnownLocation|requestLocationUpdates|AMapLocation|getLatitude|getLongitude|LocationManager", re.I),
 "net": re.compile(r"HttpURLConnection|openConnection\(|OkHttpClient|Request\.Builder|HttpPost|HttpGet|new URL\(|\.post\(|\.get\(\)|Retrofit|HttpsURLConnection|Downloader|startDownload|SyncAdapter", re.I),
 "track": re.compile(r"OneTrack|TrackEvent|\.track\(|trackEvent|recordEvent|MiStat|onetrack|reportEvent|EVENT_NAME|\"event_name\"|sendEvent", re.I),
}
hits = {k: collections.defaultdict(list) for k in pats}
host_rx = re.compile(r"https?://[A-Za-z0-9._-]+\.[A-Za-z]{2,}[A-Za-z0-9._~:/?#@!$&()*+,;=%-]{0,80}")
hosts = collections.Counter()
nfiles = 0
for dp, dn, fn in os.walk(base):
    if skip.search(dp + "\\"): continue
    for f in fn:
        if not f.endswith(".java"): continue
        p = os.path.join(dp, f); nfiles += 1
        rel = p[len(base) + 1:]
        try: lines = open(p, encoding="utf-8", errors="replace").read().splitlines()
        except OSError: continue
        for i, l in enumerate(lines, 1):
            for k, rx in pats.items():
                if rx.search(l): hits[k][rel].append((i, l.strip()[:150]))
            for m in host_rx.finditer(l):
                h = re.match(r"https?://([^/:?#]+)", m.group(0)).group(1)
                if not re.search(r"schemas|w3\.org|apache\.org|android\.com|xmlpull|google\.com|example", h): hosts[(h, rel)] += 1
print("java files scanned (excluding bundled libs):", nfiles)
for k in ("ident", "loc"):
    print(f"\n== {k}: {sum(len(v) for v in hits[k].values())} hits in {len(hits[k])} files")
    for rel, v in sorted(hits[k].items(), key=lambda x: -len(x[1]))[:12]:
        for i, t in v[:2]: print(f"  {rel}:{i}: {t}")
print("\n== hosts (host -> files)")
byh = collections.defaultdict(set)
for (h, rel), c in hosts.items(): byh[h].add(rel)
for h, fs in sorted(byh.items()): print(f"  {h:46s} {sorted(fs)[:3]}")
