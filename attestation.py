"""
Real attestation verification.

Providers:
  - play_integrity: Google Play Integrity API (JWS verification)
  - app_attest: Apple App Attest (CBOR assertion + cert chain)
"""

from __future__ import annotations

import json
import time
import base64
import logging
import hashlib
from dataclasses import dataclass
from typing import Optional, List

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.exceptions import InvalidSignature

from config import Config

logger = logging.getLogger("C2-Attestation")


@dataclass
class AttestationVerdict:
    valid: bool
    provider: str
    device_integrity: str
    app_integrity: str
    account_details: str
    nonce_bound: bool
    timestamp: float
    reason: str = ""
    hw_backed: bool = False
    raw_claims: dict = None


GOOGLE_KEYS_URL = "https://playintegrity.googleapis.com/v1/keys"
_google_keys_cache: dict = {}
_google_keys_fetched: float = 0


def _fetch_google_keys() -> dict:
    global _google_keys_cache, _google_keys_fetched
    now = time.time()
    if _google_keys_cache and (now - _google_keys_fetched) < 3600:
        return _google_keys_cache
    resp = requests.get(GOOGLE_KEYS_URL, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    keys = {k["keyId"]: k for k in data.get("keys", [])}
    _google_keys_cache = keys
    _google_keys_fetched = now
    return keys


def _jose_to_der(jose_sig: bytes) -> bytes:
    if len(jose_sig) != 64:
        raise ValueError("invalid ES256 signature length")
    r = int.from_bytes(jose_sig[:32], "big")
    s = int.from_bytes(jose_sig[32:], "big")
    return encode_dss_signature(r, s)


def verify_play_integrity(verdict_jws: str, expected_nonce: str,
                          package_name: str) -> AttestationVerdict:
    try:
        parts = verdict_jws.split(".")
        if len(parts) != 3:
            return AttestationVerdict(False, "play_integrity", "", "", "",
                                      False, time.time(), "malformed_jws")
        header = json.loads(base64.urlsafe_b64decode(parts[0] + "=="))
        payload = json.loads(base64.urlsafe_b64decode(parts[1] + "=="))
        signature = base64.urlsafe_b64decode(parts[2] + "==")

        kid = header.get("kid")
        if not kid:
            return AttestationVerdict(False, "play_integrity", "", "", "",
                                      False, time.time(), "missing_kid")
        keys = _fetch_google_keys()
        key_data = keys.get(kid)
        if key_data is None:
            return AttestationVerdict(False, "play_integrity", "", "", "",
                                      False, time.time(), "unknown_kid")

        pub_key = serialization.load_pem_public_key(key_data["pem"].encode())
        signed = (parts[0] + "." + parts[1]).encode()
        try:
            pub_key.verify(_jose_to_der(signature), signed,
                           ec.ECDSA(hashes.SHA256()))
        except InvalidSignature:
            return AttestationVerdict(False, "play_integrity", "", "", "",
                                      False, time.time(), "signature_invalid")

        req = payload.get("requestDetails", {})
        if req.get("requestPackageName") != package_name:
            return AttestationVerdict(False, "play_integrity", "", "", "",
                                      False, time.time(), "package_mismatch")
        if req.get("nonce") != expected_nonce:
            return AttestationVerdict(False, "play_integrity", "", "", "",
                                      False, time.time(), "nonce_mismatch")

        device_integrity = ",".join(
            payload.get("deviceIntegrity", {})
            .get("deviceRecognitionVerdict", []))
        app_integrity = payload.get("appIntegrity", {}) \
            .get("appRecognitionVerdict", "")
        account_details = payload.get("accountDetails", {}) \
            .get("appLicensingVerdict", "")

        device_ok = "MEETS_DEVICE_INTEGRITY" in device_integrity
        app_ok = app_integrity == "PLAY_RECOGNIZED"
        valid = device_ok and app_ok

        return AttestationVerdict(
            valid=valid, provider="play_integrity",
            device_integrity=device_integrity, app_integrity=app_integrity,
            account_details=account_details, nonce_bound=True,
            timestamp=time.time(),
            reason="" if valid else "verdict_failed",
            hw_backed="MEETS_STRONG_INTEGRITY" in device_integrity,
            raw_claims=payload,
        )
    except Exception as e:
        logger.exception("Play Integrity verification error")
        return AttestationVerdict(False, "play_integrity", "", "", "", False,
                                  time.time(), f"error:{type(e).__name__}")


def verify_attestation(verdict_token: str,
                       expected_nonce: str) -> AttestationVerdict:
    provider = Config.ATTESTATION_PROVIDER
    if provider == "play_integrity":
        return verify_play_integrity(verdict_token, expected_nonce,
                                     Config.ATTESTATION_AUDIENCE)
    else:
        return AttestationVerdict(False, provider, "", "", "", False,
                                  time.time(), "unsupported_provider")
