# Gelkansoft lisans istemcisi v1.1.1 -- DEGISTIRME, yerel yama yapma.
# Asil kopya: D:\Projects\gelkansoft.com\koruma\istemci\lisans_istemcisi (koruma/lisans-standardi.md 4). Urune ozgu tek dosya: urun_ayari.py
"""Ed25519 signature verification in pure Python (RFC 8032 section 6 reference), with its own
SHA-512 (FIPS 180-4).

Why not `cryptography` or `hashlib`: they live in separate .pyd/.dll files next to the exe.
Replacing one of them with a build whose verify() always succeeds (or whose hash returns
attacker-chosen values) would unlock Pro without touching the exe, which the integrity
signature covers. This module is compiled into the exe by Nuitka.

Verification only: signing happens on the server and the build machine.
"""

# -- SHA-512 -------------------------------------------------------------------

_M64 = (1 << 64) - 1


def _ilk_asallar(n):
    asallar, aday = [], 2
    while len(asallar) < n:
        if all(aday % a for a in asallar if a * a <= aday):
            asallar.append(aday)
        aday += 1
    return asallar


def _kok(x, derece):
    """Integer floor of the n-th root (Newton)."""
    y = 1 << ((x.bit_length() + derece - 1) // derece)
    while True:
        z = ((derece - 1) * y + x // y ** (derece - 1)) // derece
        if z >= y:
            return y
        y = z


# FIPS 180-4 4.2.3 / 5.3.5: first 64 bits of the fractional parts of the cube roots of the
# first 80 primes, and of the square roots of the first 8 primes.
_K = [_kok(p << 192, 3) & _M64 for p in _ilk_asallar(80)]
_H0 = [_kok(p << 128, 2) & _M64 for p in _ilk_asallar(8)]


def _dondur(x, n):
    return ((x >> n) | (x << (64 - n))) & _M64


def sha512(veri):
    veri = bytes(veri)
    uzunluk = len(veri) * 8
    veri += b"\x80" + b"\x00" * ((111 - len(veri)) % 128) + uzunluk.to_bytes(16, "big")
    h = list(_H0)
    for i in range(0, len(veri), 128):
        w = [int.from_bytes(veri[i + 8 * j:i + 8 * j + 8], "big") for j in range(16)]
        for t in range(16, 80):
            s0 = _dondur(w[t - 15], 1) ^ _dondur(w[t - 15], 8) ^ (w[t - 15] >> 7)
            s1 = _dondur(w[t - 2], 19) ^ _dondur(w[t - 2], 61) ^ (w[t - 2] >> 6)
            w.append((w[t - 16] + s0 + w[t - 7] + s1) & _M64)
        a, b, c, d, e, f, g, hh = h
        for t in range(80):
            t1 = (hh + (_dondur(e, 14) ^ _dondur(e, 18) ^ _dondur(e, 41)) + ((e & f) ^ (~e & g))
                  + _K[t] + w[t]) & _M64
            t2 = ((_dondur(a, 28) ^ _dondur(a, 34) ^ _dondur(a, 39)) + ((a & b) ^ (a & c) ^ (b & c))) & _M64
            a, b, c, d, e, f, g, hh = (t1 + t2) & _M64, a, b, c, (d + t1) & _M64, e, f, g
        h = [(x + y) & _M64 for x, y in zip(h, (a, b, c, d, e, f, g, hh))]
    return b"".join(x.to_bytes(8, "big") for x in h)


# -- Ed25519 (RFC 8032 section 6) ------------------------------------------------

_P = 2 ** 255 - 19
_Q = 2 ** 252 + 27742317777372353535851937790883648493


def _ters(x):
    return pow(x, _P - 2, _P)


_D = -121665 * _ters(121666) % _P
_KOK_EKSI_1 = pow(2, (_P - 1) // 4, _P)


def _topla(p, q):
    a = (p[1] - p[0]) * (q[1] - q[0]) % _P
    b = (p[1] + p[0]) * (q[1] + q[0]) % _P
    c = 2 * p[3] * q[3] * _D % _P
    d = 2 * p[2] * q[2] % _P
    e, f, g, h = b - a, d - c, d + c, b + a
    return (e * f, g * h, f * g, e * h)


def _carp(s, p):
    q = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            q = _topla(q, p)
        p = _topla(p, p)
        s >>= 1
    return q


def _esit(p, q):
    return (p[0] * q[2] - q[0] * p[2]) % _P == 0 and (p[1] * q[2] - q[1] * p[2]) % _P == 0


def _x_bul(y, isaret):
    if y >= _P:
        return None
    x2 = (y * y - 1) * _ters(_D * y * y + 1)
    if x2 == 0:
        return None if isaret else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P != 0:
        x = x * _KOK_EKSI_1 % _P
    if (x * x - x2) % _P != 0:
        return None
    if (x & 1) != isaret:
        x = _P - x
    return x


def _ac(s):
    y = int.from_bytes(s, "little")
    isaret = y >> 255
    y &= (1 << 255) - 1
    x = _x_bul(y, isaret)
    return None if x is None else (x, y, 1, x * y % _P)


_GY = 4 * _ters(5) % _P
_GX = _x_bul(_GY, 0)
_G = (_GX, _GY, 1, _GX * _GY % _P)


def dogrula(acik_anahtar, mesaj, imza):
    """True only for a valid signature. Never raises on malformed input."""
    if len(acik_anahtar) != 32 or len(imza) != 64:
        return False
    a = _ac(acik_anahtar)
    r = _ac(imza[:32])
    if a is None or r is None:
        return False
    s = int.from_bytes(imza[32:], "little")
    if s >= _Q:
        return False
    h = int.from_bytes(sha512(bytes(imza[:32]) + bytes(acik_anahtar) + bytes(mesaj)), "little") % _Q
    return _esit(_carp(s, _G), _topla(r, _carp(h, a)))
