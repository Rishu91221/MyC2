import base64 as _b64
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from cryptography.hazmat.primitives import serialization

from double_ratchet import (
    initialize_ratchet,
    ratchet_encrypt,
    ratchet_decrypt,
    RatchetState,
    MAX_SKIP,
)


def _keypair():
    priv = X25519PrivateKey.generate()
    priv_bytes = priv.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    )
    pub_bytes = priv.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return priv_bytes, pub_bytes


def _pair():
    a_priv, a_pub = _keypair()
    b_priv, b_pub = _keypair()
    shared = os.urandom(32)
    alice = initialize_ratchet(shared, a_priv, a_pub, b_pub,
                               we_are_initiator=True)
    bob = initialize_ratchet(shared, b_priv, b_pub, a_pub,
                             we_are_initiator=False)
    return alice, bob


# 1. Round trip -------------------------------------------------------------
def test_ratchet_roundtrip():
    alice, bob = _pair()
    msg = b"hello ratchet"
    token = ratchet_encrypt(alice, msg)
    assert ratchet_decrypt(bob, token) == msg


# 2. Chain advances ---------------------------------------------------------
def test_ratchet_chain_advances():
    alice, _ = _pair()
    before = alice.send_chain
    t1 = ratchet_encrypt(alice, b"m1")
    c1 = alice.send_chain
    t2 = ratchet_encrypt(alice, b"m2")
    c2 = alice.send_chain
    t3 = ratchet_encrypt(alice, b"m3")
    c3 = alice.send_chain
    assert t1 != t2 and t2 != t3 and t1 != t3
    assert len({before, c1, c2, c3}) == 4


# 3. Out-of-order delivery, no ratchet --------------------------------------
def test_ratchet_out_of_order():
    alice, bob = _pair()
    t1 = ratchet_encrypt(alice, b"one")
    t2 = ratchet_encrypt(alice, b"two")
    t3 = ratchet_encrypt(alice, b"three")
    assert ratchet_decrypt(bob, t2) == b"two"
    assert ratchet_decrypt(bob, t1) == b"one"
    assert ratchet_decrypt(bob, t3) == b"three"


# 4. Dropped message followed by later message ------------------------------
def test_dropped_message_then_later_message():
    alice, bob = _pair()
    t1 = ratchet_encrypt(alice, b"m1")
    t2 = ratchet_encrypt(alice, b"m2")  # never delivered
    t3 = ratchet_encrypt(alice, b"m3")
    assert ratchet_decrypt(bob, t1) == b"m1"
    assert ratchet_decrypt(bob, t3) == b"m3"
    t4 = ratchet_encrypt(alice, b"m4")
    assert ratchet_decrypt(bob, t4) == b"m4"


# 5. Bidirectional with ratchet ---------------------------------------------
def test_bidirectional_with_ratchet():
    alice, bob = _pair()

    a1 = ratchet_encrypt(alice, b"A1")
    assert ratchet_decrypt(bob, a1) == b"A1"

    b1 = ratchet_encrypt(bob, b"B1")
    assert ratchet_decrypt(alice, b1) == b"B1"

    a2 = ratchet_encrypt(alice, b"A2")
    assert ratchet_decrypt(bob, a2) == b"A2"

    b2 = ratchet_encrypt(bob, b"B2")
    assert ratchet_decrypt(alice, b2) == b"B2"


# 6. Skipped message recovery after ratchet ---------------------------------
def test_skipped_message_recovery_after_ratchet():
    alice, bob = _pair()

    a1 = ratchet_encrypt(alice, b"A1")
    a2 = ratchet_encrypt(alice, b"A2")

    # Bob receives A2 first -> A1 skipped on the old chain.
    assert ratchet_decrypt(bob, a2) == b"A2"

    # Force a DH ratchet: Bob replies, Alice decrypts, Bob replies again,
    # Alice decrypts. Alice's next send will trigger a sending-side ratchet.
    b1 = ratchet_encrypt(bob, b"B1")
    assert ratchet_decrypt(alice, b1) == b"B1"
    b2 = ratchet_encrypt(bob, b"B2")
    assert ratchet_decrypt(alice, b2) == b"B2"

    a3 = ratchet_encrypt(alice, b"A3")
    assert ratchet_decrypt(bob, a3) == b"A3"

    # Now recover the previously-skipped A1.
    assert ratchet_decrypt(bob, a1) == b"A1"


# 7. Replay rejection -------------------------------------------------------
def test_replay_rejection():
    alice, bob = _pair()
    token = ratchet_encrypt(alice, b"once")
    assert ratchet_decrypt(bob, token) == b"once"
    assert ratchet_decrypt(bob, token) is None


# Malformed tokens ----------------------------------------------------------
def test_malformed_tokens_return_none():
    alice, bob = _pair()
    # Generate a valid token so the wire shape is right, then corrupt it.
    valid = ratchet_encrypt(alice, b"x")

    assert ratchet_decrypt(bob, "not base64!!!") is None
    assert ratchet_decrypt(bob, "") is None
    assert ratchet_decrypt(bob, "AAAA") is None

    raw = bytearray(_b64.b64decode(valid))
    raw[0] = 99
    assert ratchet_decrypt(bob, _b64.b64encode(bytes(raw)).decode()) is None

    raw = bytearray(_b64.b64decode(valid))
    raw[1] = 99
    assert ratchet_decrypt(bob, _b64.b64encode(bytes(raw)).decode()) is None

    raw = bytearray(_b64.b64decode(valid))
    raw[2] = 99
    assert ratchet_decrypt(bob, _b64.b64encode(bytes(raw)).decode()) is None

    # Truncated valid token.
    raw = _b64.b64decode(valid)
    truncated = _b64.b64encode(raw[:20]).decode()
    assert ratchet_decrypt(bob, truncated) is None

    # None of the garbage may have damaged Bob: the valid token still opens.
    assert ratchet_decrypt(bob, valid) == b"x"


# Blob round-trip -----------------------------------------------------------
def test_blob_roundtrip():
    alice, _ = _pair()
    ratchet_encrypt(alice, b"x")
    blob = alice.to_blob()
    alice2 = RatchetState.from_blob(blob)
    assert alice2.to_blob() == blob
    assert alice2.root_key == alice.root_key
    assert alice2.send_chain == alice.send_chain
    assert alice2.dh_self_pub == alice.dh_self_pub
    assert alice2.skipped == alice.skipped


# MAX_SKIP enforcement ------------------------------------------------------
def test_max_skip_enforced():
    alice, bob = _pair()
    # Burn 70 messages on Alice's send chain without delivering any.
    tokens = [ratchet_encrypt(alice, b"x") for _ in range(70)]
    # Bob receives the 70th directly -> must exceed MAX_SKIP (64).
    assert ratchet_decrypt(bob, tokens[69]) is None


# ---------------------------------------------------------------------------
# Additional coverage
# ---------------------------------------------------------------------------
def test_max_skip_boundary_allowed():
    alice, bob = _pair()
    tokens = [ratchet_encrypt(alice, b"x") for _ in range(MAX_SKIP + 1)]
    # Skipping exactly MAX_SKIP messages is allowed.
    assert ratchet_decrypt(bob, tokens[MAX_SKIP]) == b"x"
    # ...and the skipped ones are recoverable.
    assert ratchet_decrypt(bob, tokens[0]) == b"x"


def test_long_ping_pong_conversation():
    alice, bob = _pair()
    for i in range(25):
        m = b"A%d" % i
        assert ratchet_decrypt(bob, ratchet_encrypt(alice, m)) == m
        m = b"B%d" % i
        assert ratchet_decrypt(alice, ratchet_encrypt(bob, m)) == m


def test_bob_can_speak_first():
    alice, bob = _pair()
    t = ratchet_encrypt(bob, b"bob first")
    assert ratchet_decrypt(alice, t) == b"bob first"
    t = ratchet_encrypt(alice, b"alice reply")
    assert ratchet_decrypt(bob, t) == b"alice reply"


def test_bursts_in_each_direction():
    alice, bob = _pair()
    toks = [ratchet_encrypt(alice, b"a%d" % i) for i in range(5)]
    for i, t in enumerate(toks):
        assert ratchet_decrypt(bob, t) == b"a%d" % i
    toks = [ratchet_encrypt(bob, b"b%d" % i) for i in range(5)]
    for i, t in enumerate(toks):
        assert ratchet_decrypt(alice, t) == b"b%d" % i
    toks = [ratchet_encrypt(alice, b"c%d" % i) for i in range(5)]
    for i, t in enumerate(toks):
        assert ratchet_decrypt(bob, t) == b"c%d" % i


def test_dh_key_rotates_on_direction_change():
    alice, bob = _pair()
    pub0 = alice.dh_self_pub
    ratchet_decrypt(bob, ratchet_encrypt(alice, b"1"))
    ratchet_decrypt(alice, ratchet_encrypt(bob, b"2"))
    ratchet_encrypt(alice, b"3")
    assert alice.dh_self_pub != pub0


def test_header_keys_stay_in_sync_across_ratchets():
    alice, bob = _pair()
    for _ in range(4):
        ratchet_decrypt(bob, ratchet_encrypt(alice, b"a"))
        ratchet_decrypt(alice, ratchet_encrypt(bob, b"b"))
    # Whatever Bob will send next must open with a key Alice already holds.
    assert bob.next_send_hk in (alice.recv_hk, alice.next_recv_hk) or \
        bob.send_hk in (alice.recv_hk, alice.next_recv_hk)


def test_out_of_order_across_chain_boundary():
    alice, bob = _pair()
    a1 = ratchet_encrypt(alice, b"A1")
    a2 = ratchet_encrypt(alice, b"A2")
    a3 = ratchet_encrypt(alice, b"A3")
    assert ratchet_decrypt(bob, a1) == b"A1"

    b1 = ratchet_encrypt(bob, b"B1")
    assert ratchet_decrypt(alice, b1) == b"B1"

    a4 = ratchet_encrypt(alice, b"A4")          # new chain; pn = 3
    assert ratchet_decrypt(bob, a4) == b"A4"    # A2, A3 get cached via pn
    assert ratchet_decrypt(bob, a3) == b"A3"
    assert ratchet_decrypt(bob, a2) == b"A2"
    assert ratchet_decrypt(bob, a2) is None     # replay of recovered message


def test_skipped_survive_blob_roundtrip():
    alice, bob = _pair()
    a1 = ratchet_encrypt(alice, b"A1")
    a2 = ratchet_encrypt(alice, b"A2")
    assert ratchet_decrypt(bob, a2) == b"A2"
    assert bob.skipped
    bob2 = RatchetState.from_blob(bob.to_blob())
    assert bob2.skipped == bob.skipped
    assert ratchet_decrypt(bob2, a1) == b"A1"


def test_skipped_hk_survives_ratchet_and_blob():
    alice, bob = _pair()
    a1 = ratchet_encrypt(alice, b"A1")
    a2 = ratchet_encrypt(alice, b"A2")
    assert ratchet_decrypt(bob, a2) == b"A2"
    ratchet_decrypt(alice, ratchet_encrypt(bob, b"B1"))
    assert ratchet_decrypt(bob, ratchet_encrypt(alice, b"A3")) == b"A3"
    bob2 = RatchetState.from_blob(bob.to_blob())
    assert ratchet_decrypt(bob2, a1) == b"A1"


def test_restored_state_continues_conversation():
    alice, bob = _pair()
    ratchet_decrypt(bob, ratchet_encrypt(alice, b"1"))
    ratchet_decrypt(alice, ratchet_encrypt(bob, b"2"))
    alice = RatchetState.from_blob(alice.to_blob())
    bob = RatchetState.from_blob(bob.to_blob())
    assert ratchet_decrypt(bob, ratchet_encrypt(alice, b"3")) == b"3"
    assert ratchet_decrypt(alice, ratchet_encrypt(bob, b"4")) == b"4"


def test_aad_must_match():
    alice, bob = _pair()
    t = ratchet_encrypt(alice, b"secret", aad=b"ctx")
    assert ratchet_decrypt(bob, t, aad=b"other") is None
    # Failed attempt must not consume the message key.
    assert ratchet_decrypt(bob, t, aad=b"ctx") == b"secret"


def test_tampered_ciphertext_does_not_corrupt_state():
    alice, bob = _pair()
    good = ratchet_encrypt(alice, b"m1")
    raw = bytearray(_b64.b64decode(good))
    raw[-1] ^= 0x01
    bad = _b64.b64encode(bytes(raw)).decode()
    assert ratchet_decrypt(bob, bad) is None
    assert ratchet_decrypt(bob, good) == b"m1"
    nxt = ratchet_encrypt(alice, b"m2")
    assert ratchet_decrypt(bob, nxt) == b"m2"


def test_tampered_header_rejected():
    alice, bob = _pair()
    good = ratchet_encrypt(alice, b"m1")
    raw = bytearray(_b64.b64decode(good))
    raw[3] ^= 0x01  # outer sequence number no longer matches encrypted header
    assert ratchet_decrypt(bob, _b64.b64encode(bytes(raw)).decode()) is None
    assert ratchet_decrypt(bob, good) == b"m1"


def test_forged_future_ratchet_does_not_advance_state():
    alice, bob = _pair()
    ratchet_decrypt(bob, ratchet_encrypt(alice, b"1"))
    ratchet_decrypt(alice, ratchet_encrypt(bob, b"2"))
    root_before = bob.root_key
    garbage = _b64.b64encode(os.urandom(200)).decode()
    assert ratchet_decrypt(bob, garbage) is None
    assert bob.root_key == root_before


def test_wrong_session_cannot_decrypt():
    alice, _ = _pair()
    _, eve = _pair()
    assert ratchet_decrypt(eve, ratchet_encrypt(alice, b"x")) is None


if __name__ == "__main__":
    import traceback
    failed = 0
    for name in sorted(n for n in dir() if n.startswith("test_")):
        try:
            globals()[name]()
            print("PASS", name)
        except Exception:
            failed += 1
            print("FAIL", name)
            traceback.print_exc()
    print("failures:", failed)
    sys.exit(1 if failed else 0)
