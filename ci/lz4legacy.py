"""Legacy LZ4 frame (magic 0x184C2102) codec used by Android boot/vendor_boot
ramdisks.

Promoted and hardened from ci_local/lz4legacy.py (decompress-only, written
during the debug_adb_channel_design.md research session) -- this version adds
a real compressor so a modified cpio can be repacked back into the same
on-disk format the stock ramdisk fragments use.

The compressor deliberately uses a trivial "store" (literal-only) LZ4 block
encoding rather than a real LZ77 matcher: every block is a single sequence
token carrying nothing but literals, which is fully valid per the LZ4 block
spec (the final/only sequence in a block needs no match) and is byte-for-byte
decodable by both this module's own decompressor and any spec-compliant LZ4
implementation (verified in this session by a decompress(compress(x)) == x
round trip -- see build_debug_vendor_boot.py). It trades compression ratio
for being simple enough to get exactly right on a machine with no system
lz4/cpio/tar binaries.
"""
import struct
import sys

LEGACY_MAGIC = 0x184C2102
BLOCK_SIZE = 8 * 1024 * 1024  # matches Android mkbootfs/lz4's legacy framing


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
        out += data[i:i + lit_len]
        i += lit_len
        if i >= n:
            break
        offset = data[i] | (data[i + 1] << 8)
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
        block = data[i:i + block_size]
        i += block_size
        out += lz4_block_decompress(block)
    return bytes(out)


def _lz4_block_compress_store(data):
    """Encodes one block as a single literal-only LZ4 sequence."""
    out = bytearray()
    lit_len = len(data)
    if lit_len < 15:
        out.append(lit_len << 4)
    else:
        out.append(15 << 4)
        rem = lit_len - 15
        while rem >= 255:
            out.append(255)
            rem -= 255
        out.append(rem)
    out += data
    return bytes(out)


def lz4_legacy_compress_stream(data, block_size=BLOCK_SIZE):
    """Builds a legacy-LZ4-framed stream (magic + length-prefixed blocks)."""
    out = bytearray(struct.pack('<I', LEGACY_MAGIC))
    for i in range(0, len(data), block_size):
        chunk = data[i:i + block_size]
        comp = _lz4_block_compress_store(chunk)
        out += struct.pack('<I', len(comp))
        out += comp
    return bytes(out)


if __name__ == '__main__':
    mode, src, dst = sys.argv[1], sys.argv[2], sys.argv[3]
    with open(src, 'rb') as f:
        data = f.read()
    if mode == 'd':
        result = lz4_legacy_decompress_stream(data)
    elif mode == 'c':
        result = lz4_legacy_compress_stream(data)
    else:
        raise SystemExit("usage: lz4legacy.py <c|d> <src> <dst>")
    with open(dst, 'wb') as f:
        f.write(result)
    print(f"{mode}: {src} ({len(data)} bytes) -> {dst} ({len(result)} bytes)")
