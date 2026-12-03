import base64
import os


def test_pack_unpack_roundtrip():
    from crypto_layer import _pack, _unpack
    nonce = os.urandom(12)
    ct = os.urandom(32)
    token = _pack(2, 2, 1, 7, nonce, ct)
    parsed = _unpack(token)
    assert parsed is not None
    wire_v, alg, rv, seq, n, c = parsed
    assert wire_v == 2 and alg == 2 and rv == 1 and seq == 7
    assert n == nonce and c == ct


def test_pack_unpack_rejects_garbage():
    from crypto_layer import _unpack
    assert _unpack("not base64!!!") is None
    assert _unpack("") is None
    assert _unpack(base64.b64encode(b"short").decode()) is None


def test_hkdf_determinism():
    from crypto_layer import _hkdf
    a = _hkdf(b"input", b"salt", b"info")
    b = _hkdf(b"input", b"salt", b"info")
    assert a == b
    c = _hkdf(b"input2", b"salt", b"info")
    assert a != c


def test_encrypt_decrypt_loot_roundtrip():
    from crypto_layer import encrypt_loot, decrypt_loot, generate_dek
    dek = generate_dek()
    pt = "hello loot world"
    token = encrypt_loot(dek, "device_test", pt)
    assert decrypt_loot(dek, "device_test", token) == pt


def test_encrypt_loot_wrong_aad():
    from crypto_layer import encrypt_loot, decrypt_loot, generate_dek
    dek = generate_dek()
    token = encrypt_loot(dek, "device_a", "secret")
    assert decrypt_loot(dek, "device_b", token) is None


def test_command_roundtrip():
    from crypto_layer import encrypt_command, decrypt_command, generate_dek
    dek = generate_dek()
    token = encrypt_command(dek, "device_x", "ls -la",
                            "delivery-1", "command-1", 42)
    assert decrypt_command(dek, "device_x", token,
                           "delivery-1", "command-1") == "ls -la"


def test_command_wrong_delivery():
    from crypto_layer import encrypt_command, decrypt_command, generate_dek
    dek = generate_dek()
    token = encrypt_command(dek, "device_x", "cmd",
                            "delivery-1", "command-1", 0)
    assert decrypt_command(dek, "device_x", token,
                           "delivery-2", "command-1") is None


def test_pad_unpad():
    from crypto_layer import pad_payload, unpad_payload
    data = b"hello"
    padded = pad_payload(data, 16)
    assert len(padded) == 16
    assert unpad_payload(padded) == data


def test_operator_session():
    import time
    from crypto_layer import (issue_operator_session,
                               verify_operator_session)
    key = os.urandom(32)
    now = int(time.time())
    token = issue_operator_session(key, "alice", "admin", 600, now)
    data = verify_operator_session(key, token, now + 100)
    assert data is not None
    assert data["sub"] == "alice"
    assert data["role"] == "admin"
    assert verify_operator_session(key, token, now + 1000) is None
    assert verify_operator_session(os.urandom(32), token, now) is None


def test_loot_view_token():
    import time
    from crypto_layer import (issue_loot_view_token,
                               verify_loot_view_token)
    key = os.urandom(32)
    now = int(time.time())
    tok = issue_loot_view_token(key, "alice", 42, 300, now)
    d = verify_loot_view_token(key, tok, now + 60)
    assert d and d["op"] == "alice" and d["lid"] == 42
    assert verify_loot_view_token(key, tok, now + 1000) is None


def test_sealed_sender_deterministic():
    from crypto_layer import sealed_sender_id
    a = sealed_sender_id("psk", "dev", 1)
    b = sealed_sender_id("psk", "dev", 1)
    c = sealed_sender_id("psk", "dev", 2)
    assert a == b
    assert a != c


def test_derive_route_deterministic():
    from crypto_layer import derive_route
    seed = os.urandom(32)
    assert derive_route(seed, "poll") == derive_route(seed, "poll")
    assert derive_route(seed, "poll") != derive_route(seed, "ack")
    assert derive_route(seed, "poll").startswith("/")
    assert len(derive_route(seed, "poll")) == 25
