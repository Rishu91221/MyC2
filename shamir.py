"""
Shamir's Secret Sharing over GF(2^8).
"""

import os
import base64
import hmac
import hashlib
from typing import List, Tuple

_EXP = [0] * 512
_LOG = [0] * 256


def _init_tables():
    x = 1
    for i in range(255):
        _EXP[i] = x
        _LOG[x] = i
        x ^= (x << 1) ^ (0x11B if x & 0x80 else 0)
        x &= 0xFF
    for i in range(255, 512):
        _EXP[i] = _EXP[i - 255]


_init_tables()


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _EXP[_LOG[a] + _LOG[b]]


def _gf_div(a: int, b: int) -> int:
    if b == 0:
        raise ZeroDivisionError("GF division by zero")
    if a == 0:
        return 0
    return _EXP[(_LOG[a] - _LOG[b]) % 255]


def _gf_inv(a: int) -> int:
    if a == 0:
        raise ZeroDivisionError("GF inverse of zero")
    return _EXP[255 - _LOG[a]]


def _eval_poly(coeffs: List[int], x: int) -> int:
    acc = 0
    for c in reversed(coeffs):
        acc = _gf_mul(acc, x) ^ c
    return acc


def split_secret(secret: bytes, threshold: int,
                 total: int) -> List[Tuple[int, bytes]]:
    if not (2 <= threshold <= total <= 255):
        raise ValueError("require 2 <= threshold <= total <= 255")
    shares = [bytearray() for _ in range(total)]
    for byte in secret:
        coeffs = [byte] + [os.urandom(1)[0] for _ in range(threshold - 1)]
        for x in range(1, total + 1):
            shares[x - 1].append(_eval_poly(coeffs, x))
    return [(i + 1, bytes(s)) for i, s in enumerate(shares)]


def reconstruct_secret(shares: List[Tuple[int, bytes]]) -> bytes:
    if not shares:
        raise ValueError("no shares provided")
    length = len(shares[0][1])
    if any(len(s) != length for _, s in shares):
        raise ValueError("share length mismatch")
    xs = [x for x, _ in shares]
    if len(set(xs)) != len(xs):
        raise ValueError("duplicate share x values")
    secret = bytearray()
    for i in range(length):
        acc = 0
        for j, (xj, sj) in enumerate(shares):
            num = 1
            den = 1
            for k, (xk, _) in enumerate(shares):
                if k == j:
                    continue
                num = _gf_mul(num, xk)
                den = _gf_mul(den, xk ^ xj)
            lagrange = _gf_mul(num, _gf_inv(den))
            acc ^= _gf_mul(sj[i], lagrange)
        secret.append(acc)
    return bytes(secret)


def commitment(secret: bytes) -> bytes:
    return hashlib.sha256(b"c2-deadman-commit:" + secret).digest()


def verify_reconstruction(secret: bytes, expected_commitment: bytes) -> bool:
    return hmac.compare_digest(commitment(secret), expected_commitment)


def encode_share(x: int, share: bytes) -> str:
    return base64.b64encode(bytes([x]) + share).decode()


def decode_share(token: str) -> Tuple[int, bytes]:
    raw = base64.b64decode(token, validate=True)
    if len(raw) < 2:
        raise ValueError("share too short")
    return raw[0], raw[1:]
