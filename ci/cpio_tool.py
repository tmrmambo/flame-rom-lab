"""cpio 'newc' (070701) format reader/writer for Android boot ramdisks.

Design goal: round-trip safety.  Every existing entry is kept as the exact
original bytes it parsed from (header+name+padding+data+padding) -- this
script never re-encodes an existing entry's metadata, so there is zero risk
of silently changing an existing file's mode/uid/gid/mtime/symlink-target
while only meaning to add two new files.  Only the brand-new entries this
tool is asked to add are freshly constructed, and they are appended
immediately before a freshly rebuilt TRAILER!!! record.
"""
import struct
import sys

MAGIC = b'070701'
HEADER_LEN = 110  # 6 magic + 13*8 hex fields


def _hx(fields, off, ln=8):
    return int(fields[off:off + ln], 16)


def parse_cpio_newc(data):
    """Returns (entries, total_len_consumed).

    entries: list of dicts, each either a real file/dir/symlink entry or the
    terminal TRAILER entry (name == 'TRAILER!!!'), in original order.
    Each dict carries: name, mode, filesize, namesize, raw (original exact
    bytes for this whole entry, header+name+pad+data+pad), is_trailer.
    """
    i = 0
    n = len(data)
    entries = []
    while i < n:
        entry_start = i
        magic = data[i:i + 6]
        if magic != MAGIC:
            raise ValueError(f"bad cpio magic at offset {i}: {magic!r}")
        hdr = data[i:i + HEADER_LEN]
        fields = hdr[6:HEADER_LEN]
        mode = _hx(fields, 8)
        filesize = _hx(fields, 48)
        namesize = _hx(fields, 88)
        i += HEADER_LEN
        name = data[i:i + namesize - 1].decode('utf-8', 'replace')
        i += namesize
        pad1 = (4 - ((HEADER_LEN + namesize) % 4)) % 4
        i += pad1
        i += filesize
        pad2 = (4 - (filesize % 4)) % 4
        i += pad2
        raw = data[entry_start:i]
        is_trailer = (name == 'TRAILER!!!')
        entries.append({
            'name': name, 'mode': mode, 'filesize': filesize,
            'namesize': namesize, 'raw': raw, 'is_trailer': is_trailer,
        })
        if is_trailer:
            break
    return entries, i


def build_entry(name, mode, filedata, ino=0, uid=0, gid=0, nlink=1,
                 mtime=0, devmajor=0, devminor=0, rdevmajor=0, rdevminor=0,
                 check=0):
    """Builds one raw newc cpio entry (header+name+pad+data+pad)."""
    name_b = name.encode('utf-8') + b'\x00'
    namesize = len(name_b)
    filesize = len(filedata)
    header = MAGIC + b''.join(
        f'{v & 0xFFFFFFFF:08x}'.encode('ascii') for v in (
            ino, mode, uid, gid, nlink, mtime, filesize,
            devmajor, devminor, rdevmajor, rdevminor, namesize, check,
        )
    )
    assert len(header) == HEADER_LEN, len(header)
    buf = bytearray(header)
    buf += name_b
    pad1 = (4 - ((HEADER_LEN + namesize) % 4)) % 4
    buf += b'\x00' * pad1
    buf += filedata
    pad2 = (4 - (filesize % 4)) % 4
    buf += b'\x00' * pad2
    return bytes(buf)


def build_trailer():
    return build_entry('TRAILER!!!', 0, b'')


def inject_files(data, new_files, verbose=True):
    """new_files: list of (name, mode, content_bytes).

    Returns (new_cpio_bytes, report) where report lists original entries
    (excluding trailer) and the newly added ones, for diffing.
    """
    entries, consumed = parse_cpio_newc(data)
    if consumed != len(data):
        if verbose:
            print(f"NOTE: {len(data) - consumed} trailing bytes after "
                  f"TRAILER!!! (padding) -- preserved as-is at the end.",
                  file=sys.stderr)
    if not entries or not entries[-1]['is_trailer']:
        raise ValueError("no TRAILER!!! found -- not a valid cpio newc archive")

    body_entries = entries[:-1]
    existing_names = {e['name'] for e in body_entries}

    out = bytearray()
    for e in body_entries:
        out += e['raw']

    added = []
    # use a max_ino beyond anything already present, just to keep entries
    # individually addressable; init does not key off cpio inode numbers.
    next_ino = 100000
    for name, mode, content in new_files:
        if name in existing_names:
            raise ValueError(f"refusing to inject: '{name}' already exists "
                              f"in this ramdisk fragment")
        raw = build_entry(name, mode, content, ino=next_ino)
        out += raw
        added.append({'name': name, 'mode': mode, 'filesize': len(content)})
        next_ino += 1

    out += build_trailer()
    # preserve any trailing padding bytes that followed the original trailer
    tail = data[consumed:]
    out += tail

    report = {
        'original_entries': [
            {'name': e['name'], 'mode': e['mode'], 'filesize': e['filesize']}
            for e in body_entries
        ],
        'added_entries': added,
        'trailing_pad_bytes': len(tail),
    }
    return bytes(out), report


if __name__ == '__main__':
    import json
    # simple CLI: list entries of a cpio file
    path = sys.argv[1]
    data = open(path, 'rb').read()
    entries, consumed = parse_cpio_newc(data)
    for e in entries:
        print(f"mode={e['mode']:07o} size={e['filesize']:8d} name={e['name']}")
    print(f"consumed {consumed}/{len(data)} bytes, {len(entries)} entries "
          f"(including trailer)")
