import random
from datetime import datetime

from flask import jsonify

from config import Config
from models import Device, DeadmanState
from extensions import db
from shamir import verify_reconstruction


def negotiate_protocol(client_versions: list) -> int | None:
    supported = set(range(Config.PROTOCOL_MIN, Config.PROTOCOL_MAX + 1))
    mutual = sorted(set(client_versions) & supported, reverse=True)
    return mutual[0] if mutual else None


def compute_beacon_interval(device: Device) -> int:
    base = max(Config.BEACON_MIN_INTERVAL,
               min(device.beacon_interval, Config.BEACON_MAX_INTERVAL))
    jitter = int(base * Config.BEACON_JITTER_PCT)
    if jitter <= 0:
        return base
    return random.randint(base - jitter, base + jitter)


def deadman_heartbeat(shares_tokens: list) -> tuple:
    if len(shares_tokens) < Config.DEADMAN_THRESHOLD:
        return False, "insufficient_shares"

    from shamir import decode_share, reconstruct_secret, verify_reconstruction
    try:
        shares = [decode_share(t) for t in shares_tokens]
    except Exception:
        return False, "invalid_share"

    lengths = {len(s) for _, s in shares}
    if len(lengths) != 1:
        return False, "share_length_mismatch"

    try:
        secret = reconstruct_secret(shares)
    except Exception:
        return False, "reconstruction_failed"

    if not verify_reconstruction(secret, Config.DEADMAN_COMMITMENT):
        return False, "commitment_mismatch"

    st = DeadmanState.query.first()
    if st is None:
        st = DeadmanState(last_heartbeat=datetime.utcnow(), armed=True,
                          shares_used=len(shares))
        db.session.add(st)
    else:
        st.last_heartbeat = datetime.utcnow()
        st.armed = True
        st.shares_used = len(shares)
    return True, "armed"


def deadman_check() -> bool:
    st = DeadmanState.query.first()
    if st is None or not st.armed:
        return False
    elapsed = (datetime.utcnow() - st.last_heartbeat).total_seconds()
    return elapsed > Config.DEADMAN_TIMEOUT_SECONDS


DECOY_PATHS = {
    "/": (200, {"status": "ok", "service": "static-assets"}),
    "/admin": (403, {"err": "forbidden"}),
    "/api": (404, {"err": "not_found"}),
    "/api/v1/users": (200, {"users": []}),
    "/api/v2/status": (200, {"status": "healthy", "region": "us-east-1"}),
    "/robots.txt": (200, "User-agent: *\nDisallow: /\n"),
    "/.well-known/security.txt": (200, "Contact: mailto:security@example.com\n"),
    "/favicon.ico": (200, b""),
    "/metrics": (403, {"err": "forbidden"}),
}


def decoy_or_none(path: str):
    if path in DECOY_PATHS:
        status, body = DECOY_PATHS[path]
        if isinstance(body, dict):
            return jsonify(body), status
        if isinstance(body, str):
            return body, status, {"Content-Type": "text/plain"}
        return body, status, {"Content-Type": "application/octet-stream"}
    return None


MIMIC_PROFILES = {
    "cdn": {"server": "cloudflare", "via": "1.1 varnish", "x-cache": "HIT"},
    "cloudapi": {"server": "AmazonS3"},
    "saas": {"server": "nginx", "x-powered-by": "Express"},
}


def mimic_headers_for(profile: str) -> dict:
    return dict(MIMIC_PROFILES.get(profile, {}))
