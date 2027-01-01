import os, sys

def parse_cpio_newc(data, outdir, max_entries=100000):
    i = 0
    n = len(data)
    entries = []
    os.makedirs(outdir, exist_ok=True)
    count = 0
    while i < n and count < max_entries:
        count += 1
        magic = data[i:i+6]
        if magic != b'070701' and magic != b'070702':
            print(f"BAD MAGIC at i={i}: {magic!r}")
            break
        hdr = data[i:i+110]
        fields = hdr[6:110]
        def hx(off, ln=8):
            return int(fields[off:off+ln], 16)
        mode = hx(8)
        filesize = hx(48)
        namesize = hx(88)
        i += 110
        name = data[i:i+namesize-1].decode('utf-8', 'replace')
        i += namesize
        pad = (4 - ((110 + namesize) % 4)) % 4
        i += pad
        if name == 'TRAILER!!!':
            print(f"trailer reached at i={i}, count={count}")
            break
        filedata = data[i:i+filesize]
        i += filesize
        pad2 = (4 - (filesize % 4)) % 4
        i += pad2
        entries.append((name, mode, filesize))
        print(f"{count:4d} i={i:8d}/{n} mode={mode:07o} size={filesize:8d} name={name}", flush=True)
        is_dir = (mode & 0o170000) == 0o040000
        is_symlink = (mode & 0o170000) == 0o120000
        outpath = os.path.join(outdir, name)
        if is_dir:
            os.makedirs(outpath, exist_ok=True)
        elif is_symlink:
            pass
        else:
            d = os.path.dirname(outpath)
            if d:
                os.makedirs(d, exist_ok=True)
            try:
                with open(outpath, 'wb') as f:
                    f.write(filedata)
            except Exception as e:
                print(f"skip write {name}: {e}")
    return entries

if __name__ == '__main__':
    src = sys.argv[1]
    outdir = sys.argv[2]
    with open(src, 'rb') as f:
        data = f.read()
    print(f"data len={len(data)}")
    entries = parse_cpio_newc(data, outdir)
    print(f"{len(entries)} entries extracted from {src} to {outdir}")
