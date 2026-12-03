"""
Signal Double Ratchet (with header encryption) — standalone implementation.

Wire format (do not change):
    [0]         wire version       (1 byte, value 3)
    [1]         algorithm          (1 byte, value 3)
    [2]         ratchet version    (1 byte, value 1)
    [3:7]       sequence number    (4 bytes, big-endian uint32)
    [7:39]      sender DH pub      (32 bytes, raw X25519 public key)
    [39]        header nonce length (1 byte)
    [40:40+N]   header nonce       (N bytes, N=12)
    [..:..+2]   header ciphertext length (2 bytes, big-endian uint16)
    [..:..+M]   header ciphertext  (M bytes)
    [..:..+12]  message nonce      (12 bytes)
    [..:..]     message ciphertext (remaining bytes, includes AEAD tag)

Header plaintext (40 bytes, always):
    [0:4]    sequence number of this message (uint32, big-endian)
    [4:36]   sender DH public key (32 bytes, raw)
    [36:40]  previous sending chain length (uint32, big-endian)

Header-key schedule (the part that was broken before)
-----------------------------------------------------
Every root-KDF step yields THREE outputs: (new root, chain key, next header
key). The header key of a chain is the "next header key" produced one
ratchet step EARLIER in the same direction, so the peer already holds it
before the new DH public key arrives:

    sender   : send ratchet  -> send_hk = next_send_hk ; next_send_hk = KDF out
    receiver : header opens with next_recv_hk  => new chain
               recv ratchet  -> recv_hk = next_recv_hk ; next_recv_hk = KDF out

Skipped message keys are stored together with the header key that opened
their header, so late messages from an older chain can still be read.

decrypt is transactional: a token that fails at any point leaves the state
exactly as it was.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import struct
import time
from dataclasses import dataclass, field, fields
from typing import Dict, Optional, Tuple

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey,
    X25519PublicKey,
)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

# ---------------------------------------------------------------------------
# Domain-separation constants — WIRE FORMAT, DO NOT CHANGE
# ---------------------------------------------------------------------------
KDF_RK = b"c2-dr-root-v2"
KDF_CK = b"c2-dr-chain-v2"
KDF_MK = b"c2-dr-msg-v2"
KDF_HK = b"c2-dr-hdr-key-v2"
KDF_NH = b"c2-dr-next-hdr-v2"

# Wire constants — WIRE FORMAT, DO NOT CHANGE
WIRE_VERSION = 3
ALGORITHM = 3
RATCHET_VERSION = 1
HEADER_NONCE_LEN = 12
MESSAGE_NONCE_LEN = 12
HEADER_PLAINTEXT_LEN = 40
DH_PUB_LEN = 32
MAX_SKIP = 64
SKIPPED_MAX_AGE_SECONDS = 7 * 24 * 3600

EMPTY_CHAIN = b"\x00" * 32
EMPTY_HK = b"\x00" * 32
EMPTY_RK = b"\x00" * 32


# ---------------------------------------------------------------------------
# KDF helpers
# ---------------------------------------------------------------------------
def _hkdf(ikm: bytes, info: bytes, length: int = 32,
          salt: bytes = b"\x00" * 32) -> bytes:
    return HKDF(algorithm=SHA256(), length=length, salt=salt, info=info).derive(ikm)


def _kdf_rk(rk: bytes, dh_out: bytes) -> Tuple[bytes, bytes, bytes]:
    """Root KDF -> (new root key, chain key, next header key)."""
    out = _hkdf(dh_out, KDF_RK, length=96, salt=rk)
    return out[:32], out[32:64], out[64:96]


def _kdf_ck(ck: bytes) -> Tuple[bytes, bytes]:
    """Chain KDF: HMAC with a single byte, per spec."""
    mk = hmac.new(ck, b"\x01", hashlib.sha256).digest()
    new_ck = hmac.new(ck, b"\x02", hashlib.sha256).digest()
    return new_ck, mk


def _kdf_mk(mk_seed: bytes) -> bytes:
    return _hkdf(mk_seed, KDF_MK, length=32)


def _kdf_hk(rk: bytes, info: bytes) -> bytes:
    return _hkdf(rk, info, length=32)


# ---------------------------------------------------------------------------
# X25519 helpers
# ---------------------------------------------------------------------------
def _generate_keypair() -> Tuple[bytes, bytes]:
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


def _dh(priv_bytes: bytes, pub_bytes: bytes) -> bytes:
    priv = X25519PrivateKey.from_private_bytes(priv_bytes)
    pub = X25519PublicKey.from_public_bytes(pub_bytes)
    return priv.exchange(pub)


def _b64(x: bytes) -> str:
    return base64.b64encode(x).decode("ascii")


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
@dataclass
class RatchetState:
    root_key: bytes
    send_chain: bytes
    recv_chain: bytes
    dh_self_priv: bytes
    dh_self_pub: bytes
    dh_remote_pub: Optional[bytes]
    send_seq: int
    recv_seq: int
    prev_send_seq: int
    # (sender pub b64, seq) -> (message key, stored-at timestamp, header key)
    skipped: Dict[Tuple[str, int], Tuple[bytes, float, bytes]] = field(
        default_factory=dict)
    send_hk: bytes = EMPTY_HK
    recv_hk: bytes = EMPTY_HK
    next_send_hk: bytes = EMPTY_HK
    next_recv_hk: bytes = EMPTY_HK

    def to_blob(self) -> str:
        def b64(x: Optional[bytes]) -> Optional[str]:
            return None if x is None else base64.b64encode(x).decode("ascii")

        skipped_ser = [
            {
                "dh": k[0],
                "seq": k[1],
                "mk": base64.b64encode(v[0]).decode("ascii"),
                "ts": v[1],
                "hk": base64.b64encode(v[2]).decode("ascii"),
            }
            for k, v in self.skipped.items()
        ]
        payload = {
            "root_key": b64(self.root_key),
            "send_chain": b64(self.send_chain),
            "recv_chain": b64(self.recv_chain),
            "dh_self_priv": b64(self.dh_self_priv),
            "dh_self_pub": b64(self.dh_self_pub),
            "dh_remote_pub": b64(self.dh_remote_pub),
            "send_seq": self.send_seq,
            "recv_seq": self.recv_seq,
            "prev_send_seq": self.prev_send_seq,
            "skipped": skipped_ser,
            "send_hk": b64(self.send_hk),
            "recv_hk": b64(self.recv_hk),
            "next_send_hk": b64(self.next_send_hk),
            "next_recv_hk": b64(self.next_recv_hk),
        }
        return json.dumps(payload, separators=(",", ":"), sort_keys=True)

    @classmethod
    def from_blob(cls, blob: str) -> "RatchetState":
        def unb64(x: Optional[str]) -> Optional[bytes]:
            return None if x is None else base64.b64decode(x)

        p = json.loads(blob)
        skipped: Dict[Tuple[str, int], Tuple[bytes, float, bytes]] = {}
        for entry in p.get("skipped", []):
            skipped[(entry["dh"], int(entry["seq"]))] = (
                base64.b64decode(entry["mk"]),
                float(entry["ts"]),
                base64.b64decode(entry["hk"]) if entry.get("hk") else EMPTY_HK,
            )
        return cls(
            root_key=unb64(p["root_key"]),
            send_chain=unb64(p["send_chain"]),
            recv_chain=unb64(p["recv_chain"]),
            dh_self_priv=unb64(p["dh_self_priv"]),
            dh_self_pub=unb64(p["dh_self_pub"]),
            dh_remote_pub=unb64(p.get("dh_remote_pub")),
            send_seq=int(p["send_seq"]),
            recv_seq=int(p["recv_seq"]),
            prev_send_seq=int(p["prev_send_seq"]),
            skipped=skipped,
            send_hk=unb64(p["send_hk"]),
            recv_hk=unb64(p["recv_hk"]),
            next_send_hk=unb64(p["next_send_hk"]),
            next_recv_hk=unb64(p["next_recv_hk"]),
        )


def _clone(state: RatchetState) -> RatchetState:
    """Copy for transactional decrypt (all values are immutable except the dict)."""
    kwargs = {}
    for f in fields(RatchetState):
        v = getattr(state, f.name)
        kwargs[f.name] = dict(v) if f.name == "skipped" else v
    return RatchetState(**kwargs)


def _commit(state: RatchetState, trial: RatchetState) -> None:
    for f in fields(RatchetState):
        setattr(state, f.name, getattr(trial, f.name))


# ---------------------------------------------------------------------------
# Initialization
# ---------------------------------------------------------------------------
def initialize_ratchet(shared_secret: bytes,
                       local_priv: bytes,
                       local_pub: bytes,
                       remote_pub: bytes,
                       we_are_initiator: bool) -> RatchetState:
    """
    Both sides derive the same initial root from the out-of-band shared
    secret, then apply the same DH(local_priv, remote_pub) step. The role
    flag only controls which side begins with a populated send chain.

    Initial header keys:
        hk_a  header key of the initiator's first send chain
        hk_b  header key of the responder's first send chain
        nh    header key of the initiator's SECOND send chain (third output
              of the initial root KDF, so both sides hold it up front)
    """
    init = _hkdf(shared_secret, KDF_RK, length=64)
    root_key = init[:32]

    dh_out = _dh(local_priv, remote_pub)
    new_rk, dh_chain, nh = _kdf_rk(root_key, dh_out)

    hk_a = _kdf_hk(new_rk, KDF_HK)
    hk_b = _kdf_hk(new_rk, KDF_NH)

    if we_are_initiator:
        return RatchetState(
            root_key=new_rk,
            send_chain=dh_chain,
            recv_chain=EMPTY_CHAIN,
            dh_self_priv=local_priv,
            dh_self_pub=local_pub,
            dh_remote_pub=remote_pub,
            send_seq=0,
            recv_seq=0,
            prev_send_seq=0,
            skipped={},
            send_hk=hk_a,
            recv_hk=EMPTY_HK,
            next_send_hk=nh,
            next_recv_hk=hk_b,
        )
    else:
        return RatchetState(
            root_key=new_rk,
            send_chain=EMPTY_CHAIN,
            recv_chain=dh_chain,
            dh_self_priv=local_priv,
            dh_self_pub=local_pub,
            dh_remote_pub=remote_pub,
            send_seq=0,
            recv_seq=0,
            prev_send_seq=0,
            skipped={},
            send_hk=EMPTY_HK,
            recv_hk=hk_a,
            next_send_hk=hk_b,
            next_recv_hk=nh,
        )


# ---------------------------------------------------------------------------
# Ratchet steps
# ---------------------------------------------------------------------------
def _dh_ratchet_send(state: RatchetState) -> None:
    """
    Sending-side DH ratchet: fresh local keypair, DH with the remote pub,
    new root + send chain. The new chain's headers use the key the peer
    already holds (next_send_hk); the KDF's third output becomes the key for
    the chain after this one.
    """
    state.prev_send_seq = state.send_seq
    state.send_seq = 0

    new_priv, new_pub = _generate_keypair()
    dh_out = _dh(new_priv, state.dh_remote_pub)
    new_rk, new_send_chain, next_hk = _kdf_rk(state.root_key, dh_out)

    state.dh_self_priv = new_priv
    state.dh_self_pub = new_pub
    state.root_key = new_rk
    state.send_chain = new_send_chain

    state.send_hk = state.next_send_hk
    state.next_send_hk = next_hk


def _dh_ratchet_recv(state: RatchetState, remote_pub: bytes,
                     pn: int) -> None:
    """
    Receiving-side DH ratchet. First skip-advance the OLD receive chain to
    pn (caching keys with the old header key), then derive the new receive
    chain from DH(local_priv, remote_pub_new). No local keypair is generated;
    the send chain is cleared so the next encrypt performs a send ratchet.
    """
    if state.recv_chain != EMPTY_CHAIN and state.dh_remote_pub is not None:
        if pn - state.recv_seq > MAX_SKIP:
            raise ValueError("MAX_SKIP exceeded")
        old_pub_b64 = _b64(state.dh_remote_pub)
        while state.recv_seq < pn:
            state.recv_chain, mk_seed = _kdf_ck(state.recv_chain)
            mk = _kdf_mk(mk_seed)
            state.skipped[(old_pub_b64, state.recv_seq)] = (
                mk, time.time(), state.recv_hk)
            state.recv_seq += 1

    dh_out = _dh(state.dh_self_priv, remote_pub)
    new_rk, new_recv_chain, next_hk = _kdf_rk(state.root_key, dh_out)

    state.root_key = new_rk
    state.recv_chain = new_recv_chain
    state.recv_seq = 0
    state.dh_remote_pub = remote_pub

    state.recv_hk = state.next_recv_hk
    state.next_recv_hk = next_hk

    state.send_chain = EMPTY_CHAIN


def _skip_recv_chain(state: RatchetState, until_seq: int) -> None:
    if state.dh_remote_pub is None:
        return
    pub_b64 = _b64(state.dh_remote_pub)
    if until_seq - state.recv_seq > MAX_SKIP:
        raise ValueError("MAX_SKIP exceeded")
    while state.recv_seq < until_seq:
        state.recv_chain, mk_seed = _kdf_ck(state.recv_chain)
        mk = _kdf_mk(mk_seed)
        state.skipped[(pub_b64, state.recv_seq)] = (
            mk, time.time(), state.recv_hk)
        state.recv_seq += 1


def _prune_skipped(state: RatchetState) -> None:
    now = time.time()
    stale = [k for k, v in state.skipped.items()
             if now - v[1] > SKIPPED_MAX_AGE_SECONDS]
    for k in stale:
        state.skipped.pop(k, None)


# ---------------------------------------------------------------------------
# Encrypt
# ---------------------------------------------------------------------------
def ratchet_encrypt(state: RatchetState, plaintext: bytes,
                    aad: bytes = b"") -> str:
    # Lazily perform a sending-side DH ratchet if we have no send chain.
    if state.send_chain == EMPTY_CHAIN or state.dh_remote_pub is None:
        _dh_ratchet_send(state)

    state.send_chain, mk_seed = _kdf_ck(state.send_chain)
    mk = _kdf_mk(mk_seed)

    seq = state.send_seq
    state.send_seq += 1

    header_plain = (
        struct.pack(">I", seq)
        + state.dh_self_pub
        + struct.pack(">I", state.prev_send_seq)
    )
    assert len(header_plain) == HEADER_PLAINTEXT_LEN

    header_nonce = os.urandom(HEADER_NONCE_LEN)
    header_ct = AESGCM(state.send_hk).encrypt(header_nonce, header_plain, None)

    message_nonce = os.urandom(MESSAGE_NONCE_LEN)
    msg_ct = AESGCM(mk).encrypt(message_nonce, plaintext, header_ct + aad)

    parts = bytearray()
    parts.append(WIRE_VERSION)
    parts.append(ALGORITHM)
    parts.append(RATCHET_VERSION)
    parts += struct.pack(">I", seq)
    parts += state.dh_self_pub
    parts.append(len(header_nonce))
    parts += header_nonce
    parts += struct.pack(">H", len(header_ct))
    parts += header_ct
    parts += message_nonce
    parts += msg_ct

    return base64.b64encode(bytes(parts)).decode("ascii")


# ---------------------------------------------------------------------------
# Decrypt
# ---------------------------------------------------------------------------
def _parse_token(token: str):
    raw = base64.b64decode(token, validate=True)
    if len(raw) < 3 + 4 + DH_PUB_LEN + 1 + HEADER_NONCE_LEN + 2 + 16 + MESSAGE_NONCE_LEN:
        raise ValueError("token too short")

    wire_version = raw[0]
    algorithm = raw[1]
    ratchet_version = raw[2]
    if wire_version != WIRE_VERSION:
        raise ValueError("bad wire version")
    if algorithm != ALGORITHM:
        raise ValueError("bad algorithm")
    if ratchet_version != RATCHET_VERSION:
        raise ValueError("bad ratchet version")

    seq = struct.unpack(">I", raw[3:7])[0]
    sender_pub = raw[7:7 + DH_PUB_LEN]

    off = 7 + DH_PUB_LEN
    hdr_nonce_len = raw[off]
    off += 1
    if hdr_nonce_len != HEADER_NONCE_LEN:
        raise ValueError("bad header nonce length")
    header_nonce = raw[off:off + hdr_nonce_len]
    off += hdr_nonce_len

    hdr_ct_len = struct.unpack(">H", raw[off:off + 2])[0]
    off += 2
    header_ct = raw[off:off + hdr_ct_len]
    off += hdr_ct_len

    if len(raw) < off + MESSAGE_NONCE_LEN + 16:
        raise ValueError("token too short for message")
    message_nonce = raw[off:off + MESSAGE_NONCE_LEN]
    off += MESSAGE_NONCE_LEN
    msg_ct = raw[off:]

    return (seq, sender_pub, header_nonce, header_ct, message_nonce, msg_ct)


def _decrypt_inner(st: RatchetState, token: str,
                   aad: bytes) -> Optional[bytes]:
    _prune_skipped(st)

    seq, sender_pub, header_nonce, header_ct, message_nonce, msg_ct = \
        _parse_token(token)

    # Candidate header keys: current chain, next chain, then the header keys
    # of any chains we still hold skipped message keys for.
    candidates = []
    seen = set()
    if st.recv_hk != EMPTY_HK:
        candidates.append((st.recv_hk, "cur"))
        seen.add(st.recv_hk)
    if st.next_recv_hk != EMPTY_HK and st.next_recv_hk not in seen:
        candidates.append((st.next_recv_hk, "next"))
        seen.add(st.next_recv_hk)
    for (_mk, _ts, hk) in st.skipped.values():
        if hk != EMPTY_HK and hk not in seen:
            candidates.append((hk, "old"))
            seen.add(hk)

    header_plain = None
    used_hk = None
    kind = None
    for hk, k in candidates:
        try:
            header_plain = AESGCM(hk).decrypt(header_nonce, header_ct, None)
        except Exception:
            continue
        used_hk, kind = hk, k
        break
    if header_plain is None or len(header_plain) != HEADER_PLAINTEXT_LEN:
        return None

    hdr_seq = struct.unpack(">I", header_plain[0:4])[0]
    hdr_pub = header_plain[4:36]
    pn = struct.unpack(">I", header_plain[36:40])[0]

    if hdr_seq != seq or hdr_pub != sender_pub:
        return None

    # Case 1: skipped key cached for this (sender_pub, seq)?
    pub_b64 = _b64(sender_pub)
    cached = st.skipped.get((pub_b64, seq))
    if cached is not None:
        mk, _ts, cached_hk = cached
        if cached_hk != used_hk:
            return None
        del st.skipped[(pub_b64, seq)]
        return AESGCM(mk).decrypt(message_nonce, msg_ct, header_ct + aad)

    if kind == "old":
        return None  # old chain, key already used (replay) or never skipped

    if kind == "cur":
        # Current header key must belong to the current chain.
        if st.dh_remote_pub is None or sender_pub != st.dh_remote_pub:
            return None
    else:  # "next": must announce a new remote DH key
        if st.dh_remote_pub is not None and sender_pub == st.dh_remote_pub:
            return None
        _dh_ratchet_recv(st, sender_pub, pn)

    # Case 3: skip ahead on the current receive chain.
    if seq < st.recv_seq:
        return None  # replay
    if seq - st.recv_seq > MAX_SKIP:
        return None
    _skip_recv_chain(st, seq)

    st.recv_chain, mk_seed = _kdf_ck(st.recv_chain)
    mk = _kdf_mk(mk_seed)
    st.recv_seq += 1

    return AESGCM(mk).decrypt(message_nonce, msg_ct, header_ct + aad)


def ratchet_decrypt(state: RatchetState, token: str,
                    aad: bytes = b"") -> Optional[bytes]:
    """Returns plaintext or None. On None the state is left untouched."""
    try:
        trial = _clone(state)
        pt = _decrypt_inner(trial, token, aad)
        if pt is None:
            return None
        _commit(state, trial)
        return pt
    except Exception:
        return None
