import re, time, zipfile, os
R = r"C:\Users\mujica\flame-lab"
z = zipfile.ZipFile(os.path.join(R, "apks_out", "apk", "system", "system", "priv-app", "HTMLViewer", "HTMLViewer.apk"))
d = z.read("classes3.dex")
t = time.time(); lo = d.lower(); print("lower() %.1f MB: %.3f s" % (len(d) / 1e6, time.time() - t))
OLD = rb"anti[_\-]?fraud|fraud[_\-]?(call|sms|alert|warn)|scam[_\-]?(call|sms|alert)|fake[_\-]?(base[_\-]?station|cell)|pseudo[_\-]?base|bsm[_\-]?check|spam[_\-]?(call|sms)|harass|[a-z0-9.\-]+\.gov\.cn|95110|12321|12377|cac\.gov|miit\.gov|npc\.gov|chinacourt|mps\.gov|com\.tencent\.(mm|mobileqq|tmsdk|bugly|beacon|smtt|tbs|qqpim|tmassistant)|com\.baidu\.|com\.alipay|com\.umeng|com\.igexin|cn\.jpush|cn\.jiguang|com\.qihoo|com\.sina\.|com\.bytedance\.|com\.ss\.android|com\.amap\.|com\.autonavi|com\.huawei\.hms|com\.heytap|com\.vivo\.|com\.mob\.|com\.iflytek|com\.unionpay|com\.cmic|cn\.com\.chinatelecom|com\.chinaunicom|cn\.gov|10086\.cn|189\.cn|10010\.com|chinamobile|chinatelecom|chinaunicom|cmpassport|wo\.com\.cn|e\.189|remote[_\-]?(lock|wipe|control|disable|install|uninstall)|kill[_\-]?switch|silent[_\-]?(install|uninstall)|install[_\-]?silent|device[_\-]?lock|devicelock|simlock|force[_\-]?uninstall|remote[_\-]?config|cloud[_\-]?control|cloudcontrol|upload[_\-]?(imei|oaid|contact|sms|location|applist|app[_\-]?list|packages?)|report[_\-]?(imei|oaid|app[_\-]?list|installed)|installed[_\-]?app[_\-]?(list|report)"
NEW = OLD.replace(rb"[a-z0-9.\-]+\.gov\.cn", rb"\.gov\.cn")
old = re.compile(OLD, re.I)
t = time.time(); n = sum(1 for _ in old.finditer(d)); print("OLD (re.I, raw, leading char-class): %.2f s, %d matches" % (time.time() - t, n))
new = re.compile(NEW)
t = time.time(); n = sum(1 for _ in new.finditer(lo)); print("NEW (lowercased first, no re.I, no leading class): %.2f s, %d matches" % (time.time() - t, n))
anchors = [b"fraud", b"scam", b"fake", b"pseudo", b"harass", b".gov.cn", b"95110", b"12321", b"12377", b"cac.gov", b"miit.gov", b"com.tencent.", b"com.baidu.", b"com.alipay", b"com.umeng", b"com.igexin", b"jpush", b"jiguang", b"com.qihoo", b"com.sina.", b"com.bytedance", b"com.ss.android", b"amap", b"autonavi", b"com.huawei.hms", b"heytap", b"com.vivo.", b"com.mob.", b"iflytek", b"unionpay", b"cmic", b"chinatelecom", b"chinaunicom", b"chinamobile", b"10086", b"189.cn", b"10010", b"cmpassport", b"wo.com.cn", b"remote", b"kill", b"silent", b"lock", b"simlock", b"uninstall", b"cloud", b"upload", b"report", b"installed", b"bsm"]
t = time.time(); pos = sorted({m for a in anchors for m in [lo.find(a)] if m >= 0}); print("anchor prefilter, %d finds: %.3f s" % (len(anchors), time.time() - t))
# what does a 'pre-filter then regex' give: only run the regex when an anchor is present in the blob; most blobs have some, so test the gain on a blob that has none
junk = os.urandom(6_500_000)
t = time.time(); hit = [a for a in anchors if junk.find(a) >= 0]; print("anchor prefilter on random 6.5MB: %.3f s (%d hits)" % (time.time() - t, len(hit)))
t = time.time(); n = sum(1 for _ in old.finditer(junk)); print("OLD regex on random 6.5MB: %.2f s" % (time.time() - t))
t = time.time(); n = sum(1 for _ in new.finditer(junk.lower())); print("NEW regex on random 6.5MB: %.2f s" % (time.time() - t))
