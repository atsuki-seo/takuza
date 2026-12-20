"""Compute and cross-check the Komaji random stream test vectors.

ChaCha20 per RFC 8439 section 2.3 (32-bit block counter in word 12, 96-bit nonce).
Komaji uses key = seed, nonce = 0, counter = block index from 0.
"""
import hashlib
import hmac
import struct
import subprocess
import sys

MASK = 0xFFFFFFFF


def rotl(v, c):
    return ((v << c) & MASK) | (v >> (32 - c))


def qr(s, a, b, c, d):
    s[a] = (s[a] + s[b]) & MASK; s[d] = rotl(s[d] ^ s[a], 16)
    s[c] = (s[c] + s[d]) & MASK; s[b] = rotl(s[b] ^ s[c], 12)
    s[a] = (s[a] + s[b]) & MASK; s[d] = rotl(s[d] ^ s[a], 8)
    s[c] = (s[c] + s[d]) & MASK; s[b] = rotl(s[b] ^ s[c], 7)


def block(key: bytes, counter: int, nonce: bytes) -> bytes:
    const = [0x61707865, 0x3320646E, 0x79622D32, 0x6B206574]
    k = list(struct.unpack("<8I", key))
    n = list(struct.unpack("<3I", nonce))
    init = const + k + [counter] + n
    s = init[:]
    for _ in range(10):
        qr(s, 0, 4, 8, 12); qr(s, 1, 5, 9, 13); qr(s, 2, 6, 10, 14); qr(s, 3, 7, 11, 15)
        qr(s, 0, 5, 10, 15); qr(s, 1, 6, 11, 12); qr(s, 2, 7, 8, 13); qr(s, 3, 4, 9, 14)
    return struct.pack("<16I", *[(s[i] + init[i]) & MASK for i in range(16)])


class Stream:
    def __init__(self, seed: bytes):
        assert len(seed) == 32
        self.key = seed
        self.pos = 0  # words consumed

    def word(self) -> int:
        b, w = divmod(self.pos, 16)
        assert b < 2**32
        self.pos += 1
        return struct.unpack_from("<I", block(self.key, b, bytes(12)), 4 * w)[0]

    def uniform(self, n: int) -> int:
        assert n >= 1
        limit = 2**32 - (2**32 % n)
        x = self.word()
        while x >= limit:
            x = self.word()
        return x % n

    def shuffle(self, a):
        for i in range(len(a) - 1, 0, -1):
            j = self.uniform(i + 1)
            a[i], a[j] = a[j], a[i]

    def random_n(self, s, n):
        m = len(s)
        assert 0 <= n <= m
        idx = list(range(m))
        for i in range(m - 1, max(m - n, 1) - 1, -1):
            j = self.uniform(i + 1)
            idx[i], idx[j] = idx[j], idx[i]
        chosen = sorted(idx[m - n:])
        return [s[i] for i in chosen]


def check_rfc():
    # RFC 8439 section 2.3.2: key 00..1f, nonce 00:00:00:09:00:00:00:4a:00:00:00:00, counter 1.
    out = block(bytes(range(32)), 1, bytes.fromhex("000000090000004a00000000"))
    assert out[:16].hex() == "10f1e7e4d13b5915500fdd1fa32071c4", out[:16].hex()
    # RFC 8439 appendix A.1 test vector 1: zero key, zero nonce, counter 0.
    out = block(bytes(32), 0, bytes(12))
    assert out[:16].hex() == "76b8e0ada0f13d90405d6ae55386bd28", out[:16].hex()


def check_openssl(key: bytes, nblocks: int):
    # OpenSSL's chacha20 IV is a 4-byte little-endian counter followed by the 12-byte nonce.
    iv = bytes(16)
    r = subprocess.run(
        ["openssl", "enc", "-chacha20", "-K", key.hex(), "-iv", iv.hex()],
        input=bytes(64 * nblocks), capture_output=True, check=True)
    mine = b"".join(block(key, i, bytes(12)) for i in range(nblocks))
    assert r.stdout == mine, "openssl keystream differs"


def main():
    check_rfc()
    seed = bytes(range(32))
    check_openssl(seed, 4)
    check_openssl(bytes(32), 2)
    print("RFC 8439 vectors and openssl keystream: OK")

    s = Stream(seed)
    words = [s.word() for _ in range(8)]
    print("first 8 words:", " ".join(f"{w:08x}" for w in words))

    s = Stream(seed)
    print("uniform(6) x8:", [s.uniform(6) for _ in range(8)], "pos", s.pos)

    s = Stream(seed)
    n = 1431655766
    vals = []
    for _ in range(6):
        before = s.pos
        v = s.uniform(n)
        vals.append((v, s.pos - before))
    print(f"uniform({n}) x6 (value, words used):", vals, "pos", s.pos)

    s = Stream(seed)
    a = list(range(10))
    s.shuffle(a)
    print("shuffle 0..9:", a, "pos", s.pos)

    s = Stream(seed)
    print("random 3 from 0..9:", s.random_n(list(range(10)), 3), "pos", s.pos)

    s = Stream(seed)
    print("roll 3 d6:", [1 + s.uniform(6) for _ in range(3)], "pos", s.pos)

    # Seed commitment.
    print("sha256(seed):", hashlib.sha256(seed).hexdigest())

    # Handle example.
    hkey = bytes([0x42]) * 32
    msg = b"komaji-handle-v1" + struct.pack(">I", 57) + bytes([0]) + struct.pack(">I", 1) + struct.pack(">I", 3)
    print("handle msg:", msg.hex())
    print("handle:", "h:" + hmac.new(hkey, msg, hashlib.sha256).digest()[:16].hex())

    # Token example: piece 57 in variable slot 2, seat 1, after 3 stores into the slot.
    tmsg = b"komaji-token-v1" + bytes([0]) + struct.pack(">I", 2) + struct.pack(">I", 57) + bytes([0]) + struct.pack(">I", 1) + struct.pack(">I", 3)
    print("token msg:", tmsg.hex())
    print("token:", "t:" + hmac.new(hkey, tmsg, hashlib.sha256).digest()[:16].hex())


if __name__ == "__main__":
    sys.exit(main())
