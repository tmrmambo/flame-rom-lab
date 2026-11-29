#!/usr/bin/env python3
"""Read-only scan of a mounted firmware tree for the identifiers behind the 'Unsupported software' screen.
usage: mmscan.py <root> <outdir>
 - APK/JAR/ZIP containers: classes*.dex and lib/**/*.so members
 - every other regular file (native binaries, rc, xml, ...), chunked
Output: <outdir>/hits.tsv  (kind, container, member/file, pattern, snippet)   <outdir>/summary.txt
"""
import os, re, sys, zipfile, collections

root, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
PAT = re.compile(rb'software_version_mismatch|software_account_mismatch|show_version_mismatch|show_device_mismatch|version_mismatch|device_mismatch|lock_region|region_lock|WATU|countrycode')
SKIP_EXT = {'.ogg', '.mp3', '.png', '.jpg', '.jpeg', '.webp', '.mp4', '.ttf', '.otf', '.ttc', '.wav', '.flac', '.gif', '.m4a', '.ico', '.svg', '.webm', '.mkv'}
ZIP_EXT = {'.apk', '.jar', '.zip'}
MAX_PER_FILE = 8
CHUNK = 32 << 20


def clean(b):
    return ''.join(chr(c) if 32 <= c < 127 else '.' for c in b)


def scan_bytes(buf, found):
    for m in PAT.finditer(buf):
        s = max(0, m.start() - 60)
        snip = clean(buf[s:m.end() + 60])
        key = (m.group(0).decode(), snip)
        if key not in found and len(found) < MAX_PER_FILE * 3:
            found[key] = 1


def scan_file(path):
    found = {}
    try:
        with open(path, 'rb') as f:
            prev = b''
            while True:
                b = f.read(CHUNK)
                if not b:
                    break
                scan_bytes(prev + b, found)
                prev = b[-200:]
    except OSError:
        pass
    return found


stats = collections.Counter()
hits = open(os.path.join(out, 'hits.tsv'), 'w', encoding='utf-8')
hits.write('kind\tcontainer\tmember\tpattern\tsnippet\n')
per_pat = collections.Counter()


def emit(kind, cont, member, found):
    cnt = 0
    for (pat, snip), _ in found.items():
        hits.write('\t'.join([kind, cont, member, pat, snip]) + '\n')
        per_pat[pat] += 1
        cnt += 1
        if cnt >= MAX_PER_FILE:
            break
    hits.flush()


for dp, dn, fn in os.walk(root):
    for name in fn:
        p = os.path.join(dp, name)
        if os.path.islink(p) or not os.path.isfile(p):
            continue
        ext = os.path.splitext(name)[1].lower()
        rel = p[len(root):].lstrip('/')
        if ext in SKIP_EXT:
            stats['skipped_media'] += 1
            continue
        if ext in ZIP_EXT:
            stats['zips'] += 1
            try:
                z = zipfile.ZipFile(p)
            except Exception:
                stats['zip_open_fail'] += 1
                continue
            for zi in z.infolist():
                n = zi.filename
                if not (re.fullmatch(r'classes\d*\.dex', n) or n.endswith('.so')):
                    continue
                if zi.file_size > 300 << 20:
                    continue
                try:
                    data = z.read(zi)
                except Exception:
                    stats['member_read_fail'] += 1
                    continue
                found = {}
                scan_bytes(data, found)
                stats['zip_members'] += 1
                if found:
                    emit('zip', rel, n, found)
            continue
        try:
            size = os.path.getsize(p)
        except OSError:
            continue
        if size == 0 or size > 600 << 20:
            continue
        stats['plain_files'] += 1
        found = scan_file(p)
        if found:
            emit('file', rel, '-', found)

hits.close()
with open(os.path.join(out, 'summary.txt'), 'w', encoding='utf-8') as s:
    s.write(repr(dict(stats)) + '\n')
    s.write(repr(dict(per_pat)) + '\n')
print(dict(stats))
print(dict(per_pat))
