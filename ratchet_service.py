import base64
import logging
import os
from datetime import datetime
from typing import Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from extensions import db
from models import Device
from models_ratchet import DeviceRatchetState
from double_ratchet import (
    RatchetState, initialize_ratchet, ratchet_encrypt, ratchet_decrypt,
)
from crypto_layer import unwrap_dek
from config import Config

logger = logging.getLogger("C2-RatchetService")

RATCHET_STATE_AAD = b"c2-ratchet-state-v1"


def _load_ratchet_state(device: Device, dek: bytes) -> RatchetState:
    row = db.session.get(DeviceRatchetState, device.id)
    if row is None:
        raise RuntimeError("ratchet state not initialized for device")
    aesgcm = AESGCM(dek)
    raw = base64.b64decode(row.state_ciphertext)
    nonce, ct = raw[:12], raw[12:]
    try:
        blob = aesgcm.decrypt(nonce, ct,
                              RATCHET_STATE_AAD + device.id.encode())
    except Exception:
        logger.error("ratchet state decrypt failed for %s", device.id)
        raise
    return RatchetState.from_blob(blob.decode())


def _save_ratchet_state(device: Device, dek: bytes,
                        state: RatchetState) -> None:
    row = db.session.get(DeviceRatchetState, device.id)
    blob = state.to_blob().encode()
    aesgcm = AESGCM(dek)
    nonce = os.urandom(12)
    ct = aesgcm.encrypt(nonce, blob,
                        RATCHET_STATE_AAD + device.id.encode())
    payload = base64.b64encode(nonce + ct).decode()

    if row is None:
        row = DeviceRatchetState(
            device_id=device.id,
            state_ciphertext=payload,
            version=1,
            last_remote_dh_pub=state.dh_remote_pub.hex() if state.dh_remote_pub else None,
        )
        db.session.add(row)
    else:
        row.state_ciphertext = payload
        row.version += 1
        row.last_remote_dh_pub = state.dh_remote_pub.hex() if state.dh_remote_pub else None
        row.updated_at = datetime.utcnow()


def initialize_device_ratchet(device: Device, shared_secret: bytes,
                              remote_dh_pub: bytes, we_are_initiator: bool,
                              dek: bytes) -> None:
    state = initialize_ratchet(shared_secret, remote_dh_pub, we_are_initiator)
    _save_ratchet_state(device, dek, state)
    logger.info("Initialized ratchet for device %s (initiator=%s)",
                device.id, we_are_initiator)


def encrypt_for_device(device: Device, dek: bytes, plaintext: bytes,
                       aad: bytes = b"") -> str:
    state = _load_ratchet_state(device, dek)
    token = ratchet_encrypt(state, plaintext, aad)
    _save_ratchet_state(device, dek, state)
    return token


def decrypt_from_device(device: Device, dek: bytes, token: str,
                        aad: bytes = b"") -> Optional[bytes]:
    state = _load_ratchet_state(device, dek)
    plaintext = ratchet_decrypt(state, token, aad)
    if plaintext is not None:
        _save_ratchet_state(device, dek, state)
    return plaintext


def has_ratchet_state(device: Device) -> bool:
    return db.session.get(DeviceRatchetState, device.id) is not None
