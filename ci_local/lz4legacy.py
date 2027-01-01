import struct, sys, os

def lz4_block_decompress(data):
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        token = data[i]; i += 1
        lit_len = token >> 4
        if lit_len == 15:
            while True:
                b = data[i]; i += 1
                lit_len += b
                if b != 255:
                    break
        out += data[i:i+lit_len]
        i += lit_len
        if i >= n:
            break
        offset = data[i] | (data[i+1] << 8)
        i += 2
        match_len = token & 0x0F
        if match_len == 15:
            while True:
                b = data[i]; i += 1
                match_len += b
                if b != 255:
                    break
        match_len += 4
        start = len(out) - offset
        for k in range(match_len):
            out.append(out[start + k])
    return bytes(out)

LEGACY_MAGIC = 0x184C2102

def lz4_legacy_decompress_stream(data):
    magic = struct.unpack_from('<I', data, 0)[0]
    if magic != LEGACY_MAGIC:
        raise ValueError(f"not legacy lz4 magic: {magic:#x}")
    out = bytearray()
    i = 4
    n = len(data)
    while i + 4 <= n:
        block_size = struct.unpack_from('<I', data, i)[0]
        i += 4
        if block_size == 0 or block_size > n - i:
            break
        block = data[i:i+block_size]
        i += block_size
        out += lz4_block_decompress(block)
    return bytes(out)

if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    with open(src, 'rb') as f:
        data = f.read()
    result = lz4_legacy_decompress_stream(data)
    with open(dst, 'wb') as f:
        f.write(result)
    print(f"decompressed {src} ({len(data)} bytes) -> {dst} ({len(result)} bytes)")
