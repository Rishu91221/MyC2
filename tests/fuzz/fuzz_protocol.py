import os
import random
import base64
import argparse


def fuzz_unpack(iterations: int) -> int:
    from crypto_layer import _unpack
    crashes = 0
    for i in range(iterations):
        n = random.randint(0, 512)
        data = os.urandom(n)
        s = base64.b64encode(data).decode() if random.random() < 0.5 \
            else data.hex()
        try:
            _unpack(s)
        except Exception:
            crashes += 1
    print(f"unpack: {iterations} iters, {crashes} crashes")
    return crashes


def fuzz_ratchet_decrypt(iterations: int) -> int:
    from double_ratchet import initialize_ratchet, ratchet_decrypt
    from cryptography.hazmat.primitives.asymmetric.x25519 import (
        X25519PrivateKey)
    from cryptography.hazmat.primitives import serialization

    peer = X25519PrivateKey.generate()
    peer_pub = peer.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw)
    st = initialize_ratchet(os.urandom(32), peer_pub,
                            we_are_initiator=False)

    crashes = 0
    for i in range(iterations):
        n = random.randint(0, 4096)
        data = os.urandom(n)
        if random.random() < 0.7:
            data = base64.b64encode(data)
        try:
            ratchet_decrypt(st, data.decode("latin-1", errors="ignore"))
        except Exception:
            crashes += 1
    print(f"ratchet_decrypt: {iterations} iters, {crashes} crashes")
    return crashes


def fuzz_shamir_decode(iterations: int) -> int:
    from shamir import decode_share
    crashes = 0
    for i in range(iterations):
        n = random.randint(0, 256)
        s = base64.b64encode(os.urandom(n)).decode()
        try:
            decode_share(s)
        except Exception:
            crashes += 1
    print(f"shamir decode: {iterations} iters, {crashes} crashes")
    return crashes


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--iterations", type=int, default=10000)
    args = p.parse_args()
    total = (fuzz_unpack(args.iterations) +
             fuzz_ratchet_decrypt(args.iterations) +
             fuzz_shamir_decode(args.iterations))
    if total:
        raise SystemExit(f"{total} crashes found")
    print("no crashes")
