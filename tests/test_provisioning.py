import base64
import json
import secrets
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def _random_device_id():
    return "device_" + secrets.token_hex(6)


def test_create_and_consume(app):
    from provisioning.service import create_device, consume_token
    did = _random_device_id()
    row, url = create_device(did, created_by="test")
    assert row.token in url
    payload = consume_token(row.token, "127.0.0.1")
    assert payload is not None
    assert payload["deviceId"] == did
    assert "psk" in payload
    assert consume_token(row.token, "127.0.0.1") is None


def test_expired_token(app):
    from datetime import datetime, timedelta
    from provisioning.service import create_device, consume_token
    did = _random_device_id()
    row, url = create_device(did, created_by="test")
    row.expires_at = datetime.utcnow() - timedelta(seconds=1)
    from extensions import db
    db.session.commit()
    assert consume_token(row.token, "127.0.0.1") is None


def test_invalid_token(app):
    from provisioning.service import consume_token
    assert consume_token("nonexistent", "127.0.0.1") is None


def test_blob_decryptable(app):
    from provisioning.service import create_device, _bootstrap_key
    did = _random_device_id()
    row, url = create_device(did, created_by="test")
    nonce = base64.b64decode(row.nonce)
    ct = base64.b64decode(row.blob)
    pt = AESGCM(_bootstrap_key()).decrypt(nonce, ct, b"c2-provision-v1")
    payload = json.loads(pt.decode())
    assert payload["deviceId"] == did
