import os
import hmac
import hashlib
import base64

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes

NONCE_LEN = 12
def unpad(data: bytes) -> bytes:
    if len(data) < 4:
        return data
    pad_len = int.from_bytes(data[-4:], "big")
    if pad_len > len(data) - 4:
        return data
    return data[:-4 - pad_len]

def hkdf(ikm: bytes, salt: bytes, info: bytes, length: int = 32) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=length,
                salt=salt, info=info).derive(ikm)


def device_auth_key(psk: str, device_id: str) -> bytes:
    return hkdf(psk.encode(), device_id.encode(), b"c2-device-auth-v4")


def sealed_sender_id(psk: str, device_id: str, counter: int) -> str:
    key = hkdf(psk.encode(), device_id.encode(), b"c2-sealed-sender-v4")
    mac = hmac.new(key, str(counter).encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac[:16]).decode()


def derive_header(seed: bytes, name: str) -> str:
    d = hmac.new(seed, ("hdr:" + name).encode(),
                 hashlib.sha256).hexdigest()
    return "X-" + d[:16].upper()


def encrypt_loot(dek: bytes, device_id: str, plaintext: bytes) -> str:
    aesgcm = AESGCM(dek)
    nonce = os.urandom(NONCE_LEN)
    aad = f"{device_id}|loot|v4".encode()
    ct = aesgcm.encrypt(nonce, plaintext, aad)
    head = bytes([2, 2, 1]) + (0).to_bytes(4, "big")
    return base64.b64encode(head + nonce + ct).decode()


def decrypt_command_v2(dek: bytes, device_id: str, token: str,
                       delivery_id: str, command_id: str):
    try:
        raw = base64.b64decode(token, validate=True)
        raw = unpad(raw)
        if len(raw) < 7 + NONCE_LEN + 16:
            return None
        wire_v, alg = raw[0], raw[1]
        seq = int.from_bytes(raw[3:7], "big")
        nonce = raw[7:7 + NONCE_LEN]
        ct = raw[7 + NONCE_LEN:]
        key = hkdf(dek, device_id.encode(),
                   b"c2-ratchet-v4:srv2dev:" + str(seq).encode())
        aad = f"{device_id}|cmd|{delivery_id}:{command_id}|{seq}|v4".encode()
        return AESGCM(key).decrypt(nonce, ct, aad).decode()
    except Exception:
        return None
