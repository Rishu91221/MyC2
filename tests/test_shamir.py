import os


def test_split_reconstruct():
    from shamir import split_secret, reconstruct_secret
    secret = os.urandom(32)
    shares = split_secret(secret, threshold=3, total=5)
    assert len(shares) == 5
    assert reconstruct_secret(shares[:3]) == secret
    assert reconstruct_secret([shares[0], shares[2], shares[4]]) == secret


def test_insufficient_shares():
    from shamir import split_secret, reconstruct_secret
    secret = os.urandom(32)
    shares = split_secret(secret, threshold=3, total=5)
    assert reconstruct_secret(shares[:2]) != secret


def test_commitment():
    from shamir import commitment, verify_reconstruction
    secret = os.urandom(32)
    c = commitment(secret)
    assert verify_reconstruction(secret, c)
    assert not verify_reconstruction(os.urandom(32), c)


def test_encode_decode_share():
    from shamir import encode_share, decode_share
    tok = encode_share(7, b"\x01\x02\x03\x04")
    x, s = decode_share(tok)
    assert x == 7
    assert s == b"\x01\x02\x03\x04"


def test_gf_mul_inv():
    from shamir import _gf_mul, _gf_inv
    for a in range(1, 256):
        assert _gf_mul(a, _gf_inv(a)) == 1
