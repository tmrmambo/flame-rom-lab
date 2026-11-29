import os, re, sys, collections
R = r"C:\Users\mujica\flame-lab\thermal_out"
CONF = os.path.join(R, "conf"); OUT = os.path.join(R, "plain"); os.makedirs(OUT, exist_ok=True)
KEY = b"thermalopenssl.h"; IV = b"thermalopenssl.h"
# ---- minimal AES-128 (encrypt + decrypt), verified with FIPS-197 vectors ----
def gmul(a, b):
    p = 0
    for _ in range(8):
        if b & 1: p ^= a
        hi = a & 0x80; a = (a << 1) & 0xFF
        if hi: a ^= 0x1B
        b >>= 1
    return p
sbox = [0] * 256; p = q = 1
while True:
    p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
    q ^= q << 1; q ^= q << 2; q ^= q << 4; q &= 0xFF
    if q & 0x80: q ^= 0x09
    x = q ^ ((q << 1) | (q >> 7)) & 0xFF ^ ((q << 2) | (q >> 6)) & 0xFF ^ ((q << 3) | (q >> 5)) & 0xFF ^ ((q << 4) | (q >> 4)) & 0xFF
    sbox[p] = (x ^ 0x63) & 0xFF
    if p == 1: break
sbox[0] = 0x63
inv = [0] * 256
for i, v in enumerate(sbox): inv[v] = i
M = {n: [gmul(i, n) for i in range(256)] for n in (2, 3, 9, 11, 13, 14)}
RC = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54]
def expand(key):
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = t[1:] + t[:1]; t = [sbox[x] for x in t]; t[0] ^= RC[i // 4 - 1]
        w.append([a ^ b for a, b in zip(w[i - 4], t)])
    return [sum(w[4 * r:4 * r + 4], []) for r in range(11)]
SRI = [0, 13, 10, 7, 4, 1, 14, 11, 8, 5, 2, 15, 12, 9, 6, 3]
SRF = [0, 5, 10, 15, 4, 9, 14, 3, 8, 13, 2, 7, 12, 1, 6, 11]
def dec_block(rk, blk):
    s = [blk[i] ^ rk[10][i] for i in range(16)]
    for r in range(9, 0, -1):
        s = [inv[s[SRI[i]]] for i in range(16)]
        s = [s[i] ^ rk[r][i] for i in range(16)]
        t = [0] * 16
        for c in range(0, 16, 4):
            a0, a1, a2, a3 = s[c:c + 4]
            t[c] = M[14][a0] ^ M[11][a1] ^ M[13][a2] ^ M[9][a3]
            t[c + 1] = M[9][a0] ^ M[14][a1] ^ M[11][a2] ^ M[13][a3]
            t[c + 2] = M[13][a0] ^ M[9][a1] ^ M[14][a2] ^ M[11][a3]
            t[c + 3] = M[11][a0] ^ M[13][a1] ^ M[9][a2] ^ M[14][a3]
        s = t
    s = [inv[s[SRI[i]]] for i in range(16)]
    return bytes(s[i] ^ rk[0][i] for i in range(16))
def enc_block(rk, blk):
    s = [blk[i] ^ rk[0][i] for i in range(16)]
    for r in range(1, 10):
        s = [sbox[s[SRF[i]]] for i in range(16)]
        t = [0] * 16
        for c in range(0, 16, 4):
            a0, a1, a2, a3 = s[c:c + 4]
            t[c] = M[2][a0] ^ M[3][a1] ^ a2 ^ a3
            t[c + 1] = a0 ^ M[2][a1] ^ M[3][a2] ^ a3
            t[c + 2] = a0 ^ a1 ^ M[2][a2] ^ M[3][a3]
            t[c + 3] = M[3][a0] ^ a1 ^ a2 ^ M[2][a3]
        s = [t[i] ^ rk[r][i] for i in range(16)]
    s = [sbox[s[SRF[i]]] for i in range(16)]
    return bytes(s[i] ^ rk[10][i] for i in range(16))
k = bytes(range(16)); pt = bytes.fromhex("00112233445566778899aabbccddeeff"); ct = bytes.fromhex("69c4e0d86a7b0430d8cdb78070b4c55a")
assert enc_block(expand(k), pt) == ct and dec_block(expand(k), ct) == pt
rk = expand(KEY)
def cbc_dec(b):
    out = bytearray(); prev = IV
    for i in range(0, len(b), 16):
        blk = b[i:i + 16]; p = dec_block(rk, blk); out += bytes(x ^ y for x, y in zip(p, prev)); prev = blk
    return bytes(out)
def cbc_enc(b):
    out = bytearray(); prev = IV
    for i in range(0, len(b), 16):
        blk = bytes(x ^ y for x, y in zip(b[i:i + 16], prev)); c = enc_block(rk, blk); out += c; prev = c
    return bytes(out)
def unpad(b):
    n = b[-1]
    return b[:-n] if 1 <= n <= 16 and b[-n:] == bytes([n]) * n else None
rows = []
for f in sorted(os.listdir(CONF)):
    if not (f.startswith("thermal-") and f.endswith(".conf")): continue
    raw = open(os.path.join(CONF, f), "rb").read()
    if all(32 <= x < 127 or x in (9, 10, 13) for x in raw[:64]): continue   # already plaintext
    dec = cbc_dec(raw); pl = unpad(dec)
    padmode = "PKCS7" if pl is not None else "none/other"
    if pl is None:
        pl = dec.rstrip(b"\0")
    rt = cbc_enc(dec if padmode != "PKCS7" else pl + bytes([16 - len(pl) % 16]) * (16 - len(pl) % 16))
    open(os.path.join(OUT, f), "wb").write(pl)
    txt_ok = sum(1 for x in pl if 32 <= x < 127 or x in (9, 10, 13)) / max(1, len(pl))
    rows.append((f, len(raw), len(pl), padmode, f"{txt_ok:.3f}", "ROUNDTRIP_OK" if rt == raw else "ROUNDTRIP_DIFF"))
print("file | enc bytes | plain bytes | padding | printable | re-encrypt == original")
for r in rows: print("  ", *r, sep=" | ")
print("\nall round trips ok:", all(r[5] == "ROUNDTRIP_OK" for r in rows), "| all printable>0.99:", all(float(r[4]) > 0.99 for r in rows))
