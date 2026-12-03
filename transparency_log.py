import json
import time
import base64
import hashlib
import logging
from datetime import datetime
from typing import Optional

import requests
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

from config import Config

logger = logging.getLogger("C2-TransparencyLog")


class TransparencyLogClient:
    def __init__(self, log_url: str, signing_key: bytes,
                 public_key_url: Optional[str] = None):
        self.log_url = log_url.rstrip("/")
        self._priv = Ed25519PrivateKey.from_private_bytes(signing_key)
        self._pub = self._priv.public_key()
        self.public_key_url = public_key_url or f"{self.log_url}/pubkey"

    def public_key_pem(self) -> str:
        return self._pub.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode()

    def append(self, entry: dict) -> dict:
        canonical = json.dumps(entry, sort_keys=True).encode()
        signature = self._priv.sign(canonical)
        body = {
            "entry": entry,
            "signature": base64.b64encode(signature).decode(),
            "public_key": self.public_key_pem(),
            "timestamp": int(time.time()),
        }
        resp = requests.post(f"{self.log_url}/api/v1/log/entries",
                             json=body, timeout=15)
        resp.raise_for_status()
        return resp.json()


def publish_anchor(anchor: dict) -> Optional[dict]:
    if not Config.TRANSPARENCY_LOG_URL:
        return None
    try:
        key = base64.b64decode(Config.AUDIT_SIGN_KEY)
        client = TransparencyLogClient(Config.TRANSPARENCY_LOG_URL, key)
        entry = {
            "kind": "c2-audit-anchor-v1",
            "anchor_id": anchor.get("anchor_id"),
            "entry_id_max": anchor["entry_id_max"],
            "root_hex": anchor["root"],
            "created_at": datetime.utcnow().isoformat(),
        }
        return client.append(entry)
    except Exception as e:
        logger.exception("Transparency log publish failed: %s", e)
        return None
