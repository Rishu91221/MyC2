import os
import base64
import logging

logger = logging.getLogger("C2-Config")


def _fail(msg: str):
    raise SystemExit(f"FATAL: {msg}")


def _require(name: str) -> str:
    v = os.environ.get(name)
    if not v:
        _fail(f"required env var {name} is not set")
    return v


def _decode_b64_key(name: str, expected_len: int = 32) -> bytes:
    raw = _require(name)
    try:
        key = base64.b64decode(raw, validate=True)
    except Exception:
        _fail(f"{name} must be valid Base64")
    if len(key) != expected_len:
        _fail(f"{name} must decode to exactly {expected_len} bytes")
    return key


class Config:
    ENV = os.environ.get("C2_ENV", "development")
    REGION = os.environ.get("C2_REGION", "primary")

    MASTER_KEY: bytes = _decode_b64_key("C2_MASTER_KEY")
    ROUTE_SEED: bytes = _decode_b64_key("C2_ROUTE_SEED")
    RATCHET_SEED: bytes = _decode_b64_key("C2_RATCHET_SEED")
    AUDIT_SIGN_KEY: bytes = _decode_b64_key("C2_AUDIT_SIGN_KEY")

    PROTOCOL_MIN = int(os.environ.get("C2_PROTOCOL_MIN", 3))
    PROTOCOL_MAX = int(os.environ.get("C2_PROTOCOL_MAX", 4))
    CURRENT_WIRE_VERSION = 2
    CURRENT_RATCHET_VERSION = 1

    SQLALCHEMY_DATABASE_URI = os.environ.get("C2_DB_URI", "")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_size": int(os.environ.get("C2_DB_POOL_SIZE", 20)),
        "max_overflow": int(os.environ.get("C2_DB_MAX_OVERFLOW", 40)),
        "pool_recycle": 1800,
        "pool_timeout": 30,
    }

    MAX_CONTENT_LENGTH = int(os.environ.get("C2_MAX_REQUEST_BYTES", 16 * 1024 * 1024))
    MAX_LOOT_BYTES = int(os.environ.get("C2_MAX_LOOT_BYTES", 32 * 1024 * 1024))
    MAX_COMMAND_LEN = int(os.environ.get("C2_MAX_COMMAND_LEN", 512))
    MAX_QUEUE_DEPTH = int(os.environ.get("C2_MAX_QUEUE_DEPTH", 64))
    MAX_COMMAND_RESULT_BYTES = int(os.environ.get("C2_MAX_CMD_RESULT_BYTES", 262144))
    MAX_BATCH_OPS = int(os.environ.get("C2_MAX_BATCH_OPS", 32))
    MAX_PAGE_SIZE = int(os.environ.get("C2_MAX_PAGE_SIZE", 200))

    CHUNK_SIZE_BYTES = int(os.environ.get("C2_CHUNK_SIZE", 1048576))
    CHUNK_SESSION_TTL = int(os.environ.get("C2_CHUNK_TTL", 1800))
    CHUNK_ROOT = os.environ.get("C2_CHUNK_ROOT", "/tmp/c2-chunks")
    CHUNK_MAX_TOTAL_BYTES = int(os.environ.get("C2_CHUNK_MAX_TOTAL", 512 * 1024 * 1024))

    REPLAY_WINDOW_SECONDS = int(os.environ.get("C2_REPLAY_WINDOW", 120))
    DELIVERY_TIMEOUT_SECONDS = int(os.environ.get("C2_DELIVERY_TIMEOUT", 300))
    LOOT_VIEW_TTL_SECONDS = int(os.environ.get("C2_LOOT_VIEW_TTL", 180))
    OPERATOR_SESSION_TTL = int(os.environ.get("C2_OP_SESSION_TTL", 600))
    PSK_MAX_AGE_DAYS = int(os.environ.get("C2_PSK_MAX_AGE_DAYS", 30))
    RATCHET_MAX_SKIP = int(os.environ.get("C2_RATCHET_MAX_SKIP", 64))

    RATELIMIT_STORAGE_URI = os.environ.get("C2_RATELIMIT_STORAGE", "memory://")
    RATELIMIT_DEFAULT = os.environ.get("C2_RATELIMIT_DEFAULT", "300/minute")
    WS_MSG_PER_MINUTE = int(os.environ.get("C2_WS_MSG_PER_MINUTE", 240))

    REQUIRE_TLS = os.environ.get("C2_REQUIRE_TLS", "0") == "1"
    TRUSTED_PROXY_COUNT = int(os.environ.get("C2_TRUSTED_PROXY_COUNT", 1))
    HSTS_MAX_AGE = int(os.environ.get("C2_HSTS_MAX_AGE", 63072000))

    BEACON_MIN_INTERVAL = int(os.environ.get("C2_BEACON_MIN", 20))
    BEACON_MAX_INTERVAL = int(os.environ.get("C2_BEACON_MAX", 1200))
    BEACON_JITTER_PCT = float(os.environ.get("C2_BEACON_JITTER", 0.40))

    PAD_ALIGNMENT = int(os.environ.get("C2_PAD_ALIGNMENT", 1024))

    DEADMAN_TIMEOUT_SECONDS = int(os.environ.get("C2_DEADMAN_TIMEOUT", 43200))
    DEADMAN_THRESHOLD = int(os.environ.get("C2_DEADMAN_THRESHOLD", 3))
    DEADMAN_TOTAL_SHARES = int(os.environ.get("C2_DEADMAN_TOTAL_SHARES", 5))
    DEADMAN_COMMITMENT: bytes = base64.b64decode(
        os.environ.get("C2_DEADMAN_COMMITMENT",
                       base64.b64encode(b"\x00" * 32).decode())
    )

    FALLBACK_ENDPOINTS = [
        e.strip() for e in os.environ.get("C2_FALLBACK_ENDPOINTS", "").split(",") if e.strip()
    ]
    MIMIC_PROFILE = os.environ.get("C2_MIMIC_PROFILE", "")

    ATTESTATION_REQUIRED = os.environ.get("C2_ATTESTATION_REQUIRED", "0") == "1"
    ATTESTATION_PROVIDER = os.environ.get("C2_ATTESTATION_PROVIDER", "play_integrity")
    ATTESTATION_AUDIENCE = os.environ.get("C2_ATTESTATION_AUDIENCE", "")

    KMS_PROVIDER = os.environ.get("C2_KMS_PROVIDER", "")
    KMS_KEY_ID = os.environ.get("C2_KMS_KEY_ID", "")
    KMS_URL = os.environ.get("C2_KMS_URL", "")
    PKCS11_MODULE = os.environ.get("C2_PKCS11_MODULE", "")
    PKCS11_TOKEN = os.environ.get("C2_PKCS11_TOKEN", "")
    PKCS11_KEY_LABEL = os.environ.get("C2_PKCS11_KEY_LABEL", "c2-kek")
    PKCS11_PIN = os.environ.get("C2_PKCS11_PIN", "")

    PQ_ENABLED = os.environ.get("C2_PQ_ENABLED", "0") == "1"
    PQ_ALG = os.environ.get("C2_PQ_ALG", "ML-KEM-768")

    TRANSPARENCY_LOG_URL = os.environ.get("C2_TRANSPARENCY_LOG_URL", "")

    WEBAUTHN_ORIGIN = os.environ.get("C2_WEBAUTHN_ORIGIN", "http://127.0.0.1:5000")
    WEBAUTHN_RP_ID = os.environ.get("C2_WEBAUTHN_RP_ID", "127.0.0.1")

    AUDIT_ANCHOR_INTERVAL = int(os.environ.get("C2_AUDIT_ANCHOR_INTERVAL", 300))

    CELERY_BROKER_URL = os.environ.get("C2_CELERY_BROKER", "memory://")
    CELERY_RESULT_BACKEND = os.environ.get("C2_CELERY_RESULT", "cache+memory://")
    DECRYPT_CACHE_TTL = int(os.environ.get("C2_DECRYPT_CACHE_TTL", 120))

    CLEANUP_INTERVAL_SECONDS = int(os.environ.get("C2_CLEANUP_INTERVAL", 60))

    PUBLIC_URL = os.environ.get("C2_PUBLIC_URL", "http://127.0.0.1:5000")

    if ENV == "production":
        if not SQLALCHEMY_DATABASE_URI:
            _fail("C2_DB_URI is required when C2_ENV=production")
        if SQLALCHEMY_DATABASE_URI.startswith("sqlite"):
            _fail("SQLite is not allowed when C2_ENV=production")
        if RATELIMIT_STORAGE_URI.startswith("memory"):
            _fail("memory:// rate-limit storage is not allowed when C2_ENV=production")
        if not REQUIRE_TLS:
            _fail("C2_REQUIRE_TLS must be enabled in production")
    elif not SQLALCHEMY_DATABASE_URI:
        # SQLite path with forward slashes; works on Windows and Linux.
        here = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{here}/c2_dev.db"
