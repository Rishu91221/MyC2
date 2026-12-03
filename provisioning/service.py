"""
Provisioning service.

Creates a Device row, builds an encrypted provisioning blob containing
the PSK + server URL + route seed + ratchet seed, and stores the blob
under a one-time token.
"""

from __future__ import annotations

import os
import json
import base64
import secrets
import logging
from datetime import datetime, timedelta
from typing import Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from extensions import db
from config import Config
from crypto_layer import generate_dek, wrap_dek
from models import Device, DeviceDEKHistory, ProvisioningToken
from validation import valid_device_id

logger = logging.getLogger("C2-Provisioning")

BOOTSTRAP_KDF = b"c2-provisioning-bootstrap-v1"


def _bootstrap_key() -> bytes:
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b"c2-provision-salt",
        info=BOOTSTRAP_KDF,
    ).derive(Config.MASTER_KEY)


def _make_token() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()


def build_payload(device: Device, psk: str,
                  server_url: str,
                  route_seed_b64: str,
                  ratchet_seed_b64: str) -> dict:
    return {
        "deviceId": device.id,
        "psk": psk,
        "serverUrl": server_url,
        "routeSeed": route_seed_b64,
        "ratchetSeed": ratchet_seed_b64,
        "beaconMin": Config.BEACON_MIN_INTERVAL,
        "beaconMax": Config.BEACON_MAX_INTERVAL,
        "jitterPct": Config.BEACON_JITTER_PCT,
        "padAlignment": Config.PAD_ALIGNMENT,
        "protocolVersions": [Config.PROTOCOL_MIN, Config.PROTOCOL_MAX],
        "attestationAudience": Config.ATTESTATION_AUDIENCE,
        "attestationProvider": Config.ATTESTATION_PROVIDER,
        "fallbackEndpoints": Config.FALLBACK_ENDPOINTS,
    }


def _encrypt_payload(payload: dict) -> tuple:
    key = _bootstrap_key()
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    pt = json.dumps(payload, separators=(",", ":")).encode()
    ct = aesgcm.encrypt(nonce, pt, b"c2-provision-v1")
    return nonce, ct


def create_device(device_id: str, created_by: str = "cli",
                  ttl_hours: int = 24,
                  server_url: Optional[str] = None,
                  route_seed_b64: Optional[str] = None,
                  ratchet_seed_b64: Optional[str] = None) -> tuple:
    if not valid_device_id(device_id):
        raise ValueError("invalid device id")

    if db.session.get(Device, device_id) is not None:
        raise ValueError("device already exists")

    from werkzeug.security import generate_password_hash

    psk = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
    dek = generate_dek()

    device = Device(
        id=device_id,
        psk_hash=generate_password_hash(psk),
        psk_epoch=1,
        wrapped_dek=wrap_dek(dek, device_id, 1),
        dek_epoch=1,
        status="active",
        last_counter=0,
    )
    db.session.add(device)
    db.session.add(DeviceDEKHistory(
        device_id=device_id, epoch=1, wrapped_dek=device.wrapped_dek))

    server_url = server_url or Config.PUBLIC_URL
    if not server_url:
        raise ValueError("C2_PUBLIC_URL not set")
    route_seed_b64 = route_seed_b64 or base64.b64encode(
        Config.ROUTE_SEED).decode()
    ratchet_seed_b64 = ratchet_seed_b64 or base64.b64encode(
        Config.RATCHET_SEED).decode()

    payload = build_payload(device, psk, server_url,
                            route_seed_b64, ratchet_seed_b64)
    nonce, ct = _encrypt_payload(payload)

    token_str = _make_token()
    now = datetime.utcnow()
    row = ProvisioningToken(
        token=token_str,
        device_id=device_id,
        blob=base64.b64encode(ct).decode(),
        nonce=base64.b64encode(nonce).decode(),
        created_at=now,
        expires_at=now + timedelta(hours=ttl_hours),
        created_by=created_by,
    )
    db.session.add(row)
    db.session.commit()

    url = f"{server_url.rstrip('/')}/provision/{token_str}"
    logger.info("Provisioned device %s token=%s… expires=%s",
                device_id, token_str[:8], row.expires_at)
    return row, url


def consume_token(token_str: str, ip: str) -> Optional[dict]:
    row = ProvisioningToken.query.filter_by(token=token_str).first()
    if row is None:
        return None
    now = datetime.utcnow()
    if row.consumed_at is not None:
        logger.warning("token reuse attempt: %s from %s",
                       token_str[:8], ip)
        return None
    if row.expires_at < now:
        return None

    try:
        nonce = base64.b64decode(row.nonce)
        ct = base64.b64decode(row.blob)
        key = _bootstrap_key()
        pt = AESGCM(key).decrypt(nonce, ct, b"c2-provision-v1")
        payload = json.loads(pt.decode())
    except Exception:
        logger.exception("failed to decrypt provisioning blob")
        return None

    row.consumed_at = now
    row.consumed_by_ip = ip[:64]
    db.session.commit()
    return payload


def revoke_token(token_str: str) -> bool:
    row = ProvisioningToken.query.filter_by(token=token_str).first()
    if row is None:
        return False
    row.expires_at = datetime.utcnow()
    db.session.commit()
    return True


def purge_expired() -> int:
    cutoff = datetime.utcnow() - timedelta(days=7)
    q = ProvisioningToken.query.filter(
        (ProvisioningToken.expires_at < cutoff) |
        (ProvisioningToken.consumed_at < cutoff)
    )
    n = q.delete(synchronize_session=False)
    db.session.commit()
    return n


def bulk_create(count: int, prefix: str = "device_",
                created_by: str = "cli") -> list:
    out = []
    for i in range(count):
        did = f"{prefix}{secrets.token_hex(6)}"
        try:
            row, url = create_device(did, created_by=created_by)
            nonce = base64.b64decode(row.nonce)
            ct = base64.b64decode(row.blob)
            key = _bootstrap_key()
            pt = AESGCM(key).decrypt(nonce, ct, b"c2-provision-v1")
            payload = json.loads(pt.decode())
            out.append((did, payload["psk"], url))
        except Exception as e:
            logger.exception("bulk create failed for %s: %s", did, e)
    return out


def render_qr_png(data: str) -> bytes:
    import io
    import qrcode
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def render_qr_svg(data: str) -> str:
    import io
    import qrcode
    from qrcode.image.svg import SvgPathImage
    qr = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(image_factory=SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue().decode()
