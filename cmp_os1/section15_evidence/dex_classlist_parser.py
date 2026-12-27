import sys, zipfile, struct

def parse_dex_classes(data):
    # DEX header per https://source.android.com/docs/core/runtime/dex-format
    if data[0:4] != b'dex\n':
        raise ValueError("not dex magic: %r" % data[0:8])
    # header_item fields (little endian)
    # offsets per spec
    string_ids_size, string_ids_off = struct.unpack_from('<II', data, 0x38)
    type_ids_size, type_ids_off = struct.unpack_from('<II', data, 0x40)
    class_defs_size, class_defs_off = struct.unpack_from('<II', data, 0x60)

    def get_uleb128(off):
        result = 0
        shift = 0
        while True:
            b = data[off]
            off += 1
            result |= (b & 0x7f) << shift
            if (b & 0x80) == 0:
                break
            shift += 7
        return result, off

    def string_at(idx):
        str_off = struct.unpack_from('<I', data, string_ids_off + idx*4)[0]
        # string_data_item: uleb128 utf16_size, then MUTF-8 bytes terminated by 0
        _, off = get_uleb128(str_off)
        end = data.index(b'\x00', off)
        return data[off:end].decode('mutf-8', errors='replace') if False else data[off:end].decode('utf-8', errors='replace')

    def type_descriptor(type_idx):
        string_idx = struct.unpack_from('<I', data, type_ids_off + type_idx*4)[0]
        return string_at(string_idx)

    classes = []
    for i in range(class_defs_size):
        rec_off = class_defs_off + i*32
        class_idx = struct.unpack_from('<I', data, rec_off)[0]
        desc = type_descriptor(class_idx)
        classes.append(desc)
    return classes

def main(apk_path, out_path, filter_prefix=None):
    z = zipfile.ZipFile(apk_path)
    dex_names = sorted(n for n in z.namelist() if n.startswith('classes') and n.endswith('.dex'))
    all_classes = []
    for dn in dex_names:
        data = z.read(dn)
        classes = parse_dex_classes(data)
        all_classes.extend(classes)
    with open(out_path, 'w', encoding='utf-8') as f:
        for c in all_classes:
            f.write(c + "\n")
    print("total classes:", len(all_classes))
    if filter_prefix:
        filt = [c for c in all_classes if c.startswith(filter_prefix)]
        print(f"classes matching {filter_prefix}: {len(filt)}")
        for c in filt:
            print("  ", c)

if __name__ == '__main__':
    apk_path = sys.argv[1]
    out_path = sys.argv[2]
    filter_prefix = sys.argv[3] if len(sys.argv) > 3 else None
    main(apk_path, out_path, filter_prefix)
