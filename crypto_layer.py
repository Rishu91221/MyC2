import os
import base64
import hashlib
import hmac
import json
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

NONCE_LEN = 12
TAG_LEN = 16

WIRE_V2 = 2
ALG_AESGCM_V2 = 2

KDF_LOOT = b"c2-loot-at-rest-v4"
KDF_COMMAND = b"c2-command-v4"
KDF_AUTH = b"c2-device-auth-v4"
KDF_SESSION = b"c2-operator-session-v4"
KDF_LOOT_VIEW = b"c2-loot-view-v4"
KDF_DEK = b"c2-per-device-dek-v4"
KDF_RATCHET = b"c2-ratchet-v4"
KDF_PAD = b"c2-traffic-pad-v4"
KDF_SEAL = b"c2-sealed-sender-v4"
KDF_ATTEST = b"c2-attestation-v4"


def _hkdf(ikm: bytes, salt: bytes, info: bytes, length: int = 32) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=length, salt=salt,
                info=info).derive(ikm)


def _pack(wire_v: int, alg: int, ratchet_v: int, seq: int,
          nonce: bytes, ct: bytes) -> str:
    head = bytes([wire_v, alg, ratchet_v]) + seq.to_bytes(4, "big")
    return base64.b64encode(head + nonce + ct).decode()


def _unpack(token: str):
    try:
        raw = base64.b64decode(token, validate=True)
        if len(raw) < 7 + NONCE_LEN + TAG_LEN:
            return None
        wire_v, alg, ratchet_v = raw[0], raw[1], raw[2]
        seq = int.from_bytes(raw[3:7], "big")
        nonce = raw[7:7 + NONCE_LEN]
        ct = raw[7 + NONCE_LEN:]
        return wire_v, alg, ratchet_v, seq, nonce, ct
    except Exception:
        return None


def generate_dek() -> bytes:
    return os.urandom(32)


def wrap_dek(dek: bytes, device_id: str, epoch: int) -> bytes:
    from kms import get_backend
    return get_backend().wrap(dek, f"dek:{device_id}:{epoch}".encode())


def unwrap_dek(wrapped: bytes, device_id: str, epoch: int) -> bytes:
    from kms import get_backend
    return get_backend().unwrap(wrapped, f"dek:{device_id}:{epoch}".encode())


def ratchet_key(dek: bytes, device_id: str, direction: str, seq: int) -> bytes:
    return _hkdf(dek, salt=device_id.encode(),
                 info=KDF_RATCHET + f":{direction}:{seq}".encode())


def encrypt_loot(dek: bytes, device_id: str, plaintext: str) -> str:
    aesgcm = AESGCM(dek)
    nonce = os.urandom(NONCE_LEN)
    aad = f"{device_id}|loot|v4".encode()
    ct = aesgcm.encrypt(nonce, plaintext.encode(), aad)
    return _pack(WIRE_V2, ALG_AESGCM_V2, 1, 0, nonce, ct)


def decrypt_loot(dek: bytes, device_id: str, token: str):
    parsed = _unpack(token)
    if parsed is None:
        return None
    wire_v, alg, _rv, _seq, nonce, ct = parsed
    if wire_v != WIRE_V2 or alg != ALG_AESGCM_V2:
        return None
    try:
        return AESGCM(dek).decrypt(nonce, ct,
                                    f"{device_id}|loot|v4".encode()).decode()
    except Exception:
        return None


def encrypt_loot_raw(dek: bytes, device_id: str, plaintext_bytes: bytes) -> str:
    aesgcm = AESGCM(dek)
    nonce = os.urandom(NONCE_LEN)
    aad = f"{device_id}|loot|v4".encode()
    ct = aesgcm.encrypt(nonce, plaintext_bytes, aad)
    return _pack(WIRE_V2, ALG_AESGCM_V2, 1, 0, nonce, ct)


def decrypt_loot_raw(dek: bytes, device_id: str, token: str):
    parsed = _unpack(token)
    if parsed is None:
        return None
    wire_v, alg, _rv, _seq, nonce, ct = parsed
    if wire_v != WIRE_V2 or alg != ALG_AESGCM_V2:
        return None
    try:
        return AESGCM(dek).decrypt(nonce, ct,
                                    f"{device_id}|loot|v4".encode())
    except Exception:
        return None


def encrypt_command(dek: bytes, device_id: str, command: str,
                    delivery_id: str, command_id: str,
                    ratchet_seq: int) -> str:
    key = ratchet_key(dek, device_id, "srv2dev", ratchet_seq)
    aesgcm = AESGCM(key)
    nonce = os.urandom(NONCE_LEN)
    aad = f"{device_id}|cmd|{delivery_id}:{command_id}|{ratchet_seq}|v4".encode()
    ct = aesgcm.encrypt(nonce, command.encode(), aad)
    return _pack(WIRE_V2, ALG_AESGCM_V2, 1, ratchet_seq, nonce, ct)


def decrypt_command(dek: bytes, device_id: str, token: str,
                    delivery_id: str, command_id: str):
    parsed = _unpack(token)
    if parsed is None:
        return None
    wire_v, alg, _rv, seq, nonce, ct = parsed
    if wire_v != WIRE_V2 or alg != ALG_AESGCM_V2:
        return None
    try:
        key = ratchet_key(dek, device_id, "srv2dev", seq)
        aad = f"{device_id}|cmd|{delivery_id}:{command_id}|{seq}|v4".encode()
        return AESGCM(key).decrypt(nonce, ct, aad).decode()
    except Exception:
        return None


def device_auth_key(psk: str, device_id: str) -> bytes:
    return _hkdf(psk.encode(), salt=device_id.encode(), info=KDF_AUTH)


def sign_request(psk: str, device_id: str, method: str, path: str,
                 timestamp: str, counter: str, body: bytes) -> str:
    body_hash = hashlib.sha256(body).hexdigest()
    canonical = f"{method}\n{path}\n{timestamp}\n{counter}\n{body_hash}".encode()
    return hmac.new(device_auth_key(psk, device_id), canonical,
                    hashlib.sha256).hexdigest()


def issue_operator_session(master_key: bytes, username: str, role: str,
                           ttl: int, now: int) -> str:
    payload = json.dumps({"sub": username, "role": role,
                          "exp": now + ttl, "iat": now},
                         sort_keys=True,
                         separators=(",", ":")).encode()
    key = _hkdf(master_key, salt=b"op-session", info=KDF_SESSION)
    mac = hmac.new(key, payload, hashlib.sha256).digest()
    blob = len(payload).to_bytes(4, "big") + payload + mac
    return base64.urlsafe_b64encode(blob).decode()


def verify_operator_session(master_key: bytes, token: str, now: int):
    try:
        raw = base64.urlsafe_b64decode(token.encode())
        if len(raw) < 4 + 1 + 32:
            return None
        plen = int.from_bytes(raw[:4], "big")
        if plen < 1 or plen > len(raw) - 4 - 32:
            return None
        payload = raw[4:4 + plen]
        mac = raw[4 + plen:]
        key = _hkdf(master_key, salt=b"op-session", info=KDF_SESSION)
        expected = hmac.new(key, payload, hashlib.sha256).digest()
        if not hmac.compare_digest(mac, expected):
            return None
        data = json.loads(payload)
        if data["exp"] < now:
            return None
        return data
    except Exception:
        return None


def issue_loot_view_token(master_key: bytes, operator: str, loot_id: int,
                          ttl: int, now: int) -> str:
    payload = json.dumps({"op": operator, "lid": loot_id, "exp": now + ttl},
                         sort_keys=True,
                         separators=(",", ":")).encode()
    key = _hkdf(master_key, salt=b"loot-view", info=KDF_LOOT_VIEW)
    mac = hmac.new(key, payload, hashlib.sha256).digest()
    blob = len(payload).to_bytes(4, "big") + payload + mac
    return base64.urlsafe_b64encode(blob).decode()


def verify_loot_view_token(master_key: bytes, token: str, now: int):
    try:
        raw = base64.urlsafe_b64decode(token.encode())
        if len(raw) < 4 + 1 + 32:
            return None
        plen = int.from_bytes(raw[:4], "big")
        if plen < 1 or plen > len(raw) - 4 - 32:
            return None
        payload = raw[4:4 + plen]
        mac = raw[4 + plen:]
        key = _hkdf(master_key, salt=b"loot-view", info=KDF_LOOT_VIEW)
        expected = hmac.new(key, payload, hashlib.sha256).digest()
        if not hmac.compare_digest(mac, expected):
            return None
        data = json.loads(payload)
        if data["exp"] < now:
            return None
        return data
    except Exception:
        return None


def sealed_sender_id(psk: str, device_id: str, counter: int) -> str:
    key = _hkdf(psk.encode(), salt=device_id.encode(), info=KDF_SEAL)
    mac = hmac.new(key, str(counter).encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac[:16]).decode()


def attestation_binding(psk: str, device_id: str, nonce: str,
                        attestation_blob: bytes) -> str:
    key = _hkdf(psk.encode(), salt=device_id.encode(), info=KDF_ATTEST)
    mac = hmac.new(key, nonce.encode() + b"|" + attestation_blob,
                   hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode()

def pad_payload(data: bytes, alignment: int) -> bytes:
    if alignment <= 0:
        return data
    if alignment > 0xFFFFFFFF:
        raise ValueError("alignment too large")
    pad_len = (-len(data) - 4) % alignment
    trailer = pad_len.to_bytes(4, "big")
    return data + bytes(pad_len) + trailer


def unpad_payload(data: bytes) -> bytes:
    if len(data) < 4:
        return data
    pad_len = int.from_bytes(data[-4:], "big")
    if pad_len > len(data) - 4:
        return data
    return data[:-4 - pad_len]


def derive_route(seed: bytes, logical_name: str) -> str:
    digest = hmac.new(seed, logical_name.encode(), hashlib.sha256).hexdigest()
    return "/" + digest[:24]


def derive_header(seed: bytes, logical_name: str) -> str:
    digest = hmac.new(seed, ("hdr:" + logical_name).encode(),
                      hashlib.sha256).hexdigest()
    return "X-" + digest[:16].upper()
