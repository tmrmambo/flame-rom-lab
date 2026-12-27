import sys, zipfile

def scan_apk(apk_path, label):
    z = zipfile.ZipFile(apk_path)
    print(f"=== {label}: {apk_path} ===")
    interesting = []
    for info in z.infolist():
        n = info.filename
        if n.startswith('assets/') or n.startswith('res/raw') or n.startswith('res/raw-'):
            interesting.append(info)
    print(f" total assets/res-raw entries: {len(interesting)}")
    dex_magic = b'dex\n035\x00'
    hits = []
    for info in interesting:
        try:
            data = z.read(info.filename)
        except Exception as e:
            print("   ERROR reading", info.filename, e)
            continue
        head = data[:8]
        is_dex = head[:4] == b'dex\n'
        # entropy-ish heuristic: size vs extension
        ext = info.filename.rsplit('.',1)[-1].lower() if '.' in info.filename else '<noext>'
        known_exts = {'png','jpg','jpeg','webp','json','xml','ttf','otf','txt','html','htm','css','js','gif','svg','mp3','mp4','wav','ogg','lottie','zip'}
        flag = ''
        if is_dex:
            flag = 'DEX_MAGIC'
        elif ext not in known_exts and info.file_size > 20000:
            flag = 'UNUSUAL_LARGE_UNKNOWN_EXT'
        if flag:
            hits.append((info.filename, info.file_size, ext, flag, head[:16]))
    print(f" flagged entries: {len(hits)}")
    for h in hits:
        print("   ", h)
    return hits

if __name__ == '__main__':
    for label, path in [
        ("OS3 Provision", r"apks_out\apk\system_ext\priv-app\Provision\Provision.apk"),
        ("OS1 Provision", r"cmp_os1\apks_out_os1\apk\system_ext\priv-app\Provision\Provision.apk"),
    ]:
        scan_apk(path, label)
