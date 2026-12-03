"""
WebAuthn/FIDO2 operator authentication.

The WebAuthnCredential model lives in models.py.
"""

from __future__ import annotations

import os
import json
import base64
import hashlib
import logging
from datetime import datetime

from flask import jsonify, g
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding
from cryptography.exceptions import InvalidSignature

from extensions import db
from models import Operator, WebAuthnCredential
from config import Config

logger = logging.getLogger("C2-WebAuthn")


def generate_challenge() -> str:
    return base64.urlsafe_b64encode(os.urandom(32)).decode()


def verify_registration(operator: str, credential: dict,
                        expected_challenge: str) -> tuple:
    try:
        client_data = json.loads(
            base64.urlsafe_b64decode(credential["clientDataJSON"] + "=="))
        if client_data.get("challenge") != expected_challenge:
            return False, "challenge_mismatch"
        if client_data.get("origin") != Config.WEBAUTHN_ORIGIN:
            return False, "origin_mismatch"
        if client_data.get("type") != "webauthn.create":
            return False, "wrong_type"

        cred_id = credential["rawId"]
        existing = WebAuthnCredential.query.filter_by(
            credential_id=cred_id).first()
        if existing is not None:
            return False, "credential_exists"

        row = WebAuthnCredential(
            operator=operator,
            credential_id=cred_id,
            public_key=credential["response"]["attestationObject"],
            transports=",".join(credential.get("transports", [])),
            name=credential.get("name", "default"),
        )
        db.session.add(row)
        db.session.commit()
        return True, "registered"
    except Exception as e:
        logger.exception("WebAuthn registration error")
        return False, f"error:{type(e).__name__}"


def verify_assertion(operator: str, assertion: dict,
                     expected_challenge: str) -> tuple:
    try:
        cred_id = assertion["rawId"]
        row = WebAuthnCredential.query.filter_by(
            credential_id=cred_id, operator=operator).first()
        if row is None:
            return False, "unknown_credential"

        client_data = json.loads(
            base64.urlsafe_b64decode(assertion["clientDataJSON"] + "=="))
        if client_data.get("challenge") != expected_challenge:
            return False, "challenge_mismatch"
        if client_data.get("origin") != Config.WEBAUTHN_ORIGIN:
            return False, "origin_mismatch"
        if client_data.get("type") != "webauthn.get":
            return False, "wrong_type"

        auth_data = base64.urlsafe_b64decode(
            assertion["authenticatorData"] + "==")
        client_hash = hashlib.sha256(
            base64.urlsafe_b64decode(assertion["clientDataJSON"] + "==")
        ).digest()
        signed = auth_data + client_hash
        signature = base64.urlsafe_b64decode(assertion["signature"] + "==")

        pub_key = _extract_pubkey(row.public_key)
        if pub_key is None:
            return False, "invalid_stored_key"

        try:
            pub_key.verify(signature, signed, ec.ECDSA(hashes.SHA256()))
        except InvalidSignature:
            try:
                pub_key.verify(signature, signed, padding.PKCS1v15(),
                               hashes.SHA256())
            except InvalidSignature:
                return False, "signature_invalid"

        sign_count = int.from_bytes(auth_data[33:37], "big")
        if sign_count != 0 and sign_count <= row.sign_count:
            return False, "sign_count_replay"
        row.sign_count = sign_count
        row.last_used_at = datetime.utcnow()
        db.session.commit()
        return True, "verified"
    except Exception as e:
        logger.exception("WebAuthn assertion error")
        return False, f"error:{type(e).__name__}"


def _extract_pubkey(attestation_object_b64: str):
    try:
        import cbor2
        att = cbor2.loads(base64.urlsafe_b64decode(
            attestation_object_b64 + "=="))
        auth_data = att["authData"]
        offset = 37 + 16
        cred_id_len = int.from_bytes(auth_data[offset:offset + 2], "big")
        offset += 2 + cred_id_len
        cose_key = cbor2.loads(auth_data[offset:])
        x = cose_key[-2]
        y = cose_key[-3]
        from cryptography.hazmat.primitives.asymmetric import ec as _ec
        pub = _ec.EllipticCurvePublicNumbers(
            int.from_bytes(x, "big"), int.from_bytes(y, "big"),
            _ec.SECP256R1(),
        ).public_key()
        return pub
    except Exception:
        return None
