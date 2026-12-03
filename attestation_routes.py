import logging
from datetime import datetime

from flask import request, jsonify, g

from config import Config
from extensions import db
from models import Device
from models_ratchet import AttestationRecord
from attestation import verify_attestation, AttestationVerdict
from auth import lock_device_for_update
from audit import audit
from routes import HEADERS

logger = logging.getLogger("C2-AttestationRoutes")


def perform_attestation(device: Device) -> tuple:
    if not Config.ATTESTATION_REQUIRED:
        return True, "not_required"

    verdict_token = request.headers.get(HEADERS["attestation"], "")
    nonce = request.headers.get(HEADERS.get("attestation_nonce", ""), "")
    if not verdict_token or not nonce:
        data = request.get_json(silent=True) or {}
        verdict_token = verdict_token or data.get("attestation", "")
        nonce = nonce or data.get("attestation_nonce", "")
    if not verdict_token or not nonce:
        return False, "attestation_missing"

    verdict: AttestationVerdict = verify_attestation(verdict_token, nonce)

    record = AttestationRecord(
        device_id=device.id,
        provider=verdict.provider,
        valid=verdict.valid,
        device_integrity=(verdict.device_integrity or "")[:128],
        app_integrity=(verdict.app_integrity or "")[:64],
        account_details=(verdict.account_details or "")[:64],
        nonce=nonce[:128],
        reason=(verdict.reason or "")[:128],
        verified_at=datetime.utcnow(),
    )
    db.session.add(record)

    if not verdict.valid:
        return False, verdict.reason or "attestation_invalid"

    device.attestation_blob = verdict_token[:8192]
    device.attestation_verified_at = datetime.utcnow()
    return True, "verified"
