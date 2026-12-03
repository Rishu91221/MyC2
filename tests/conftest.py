import os
import base64
import secrets
import sys
from pathlib import Path

# Ensure the project root is importable.
ROOT = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(ROOT))

# Set env vars BEFORE importing app.
os.environ.setdefault("C2_ENV", "development")
os.environ.setdefault("C2_MASTER_KEY",
    base64.b64encode(secrets.token_bytes(32)).decode())
os.environ.setdefault("C2_ROUTE_SEED",
    base64.b64encode(secrets.token_bytes(32)).decode())
os.environ.setdefault("C2_RATCHET_SEED",
    base64.b64encode(secrets.token_bytes(32)).decode())
os.environ.setdefault("C2_AUDIT_SIGN_KEY",
    base64.b64encode(secrets.token_bytes(32)).decode())
os.environ.setdefault("C2_DB_URI",
    f"sqlite:///{(ROOT / 'c2_test.db').as_posix()}")
os.environ.setdefault("C2_RATELIMIT_STORAGE", "memory://")
os.environ.setdefault("C2_REQUIRE_TLS", "0")
os.environ.setdefault("C2_ATTESTATION_REQUIRED", "0")
os.environ.setdefault("C2_PUBLIC_URL", "http://testserver")
os.environ.setdefault("C2_CHUNK_ROOT", str(ROOT / "test-chunks"))
os.environ.setdefault("C2_DEADMAN_COMMITMENT",
    base64.b64encode(b"\x00" * 32).decode())

import pytest  # noqa: E402


@pytest.fixture(scope="session")
def app():
    from app import app as flask_app
    flask_app.config.update(TESTING=True)
    with flask_app.app_context():
        from extensions import db
        db.create_all()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def db_session(app):
    from extensions import db
    yield db.session
    db.session.rollback()


@pytest.fixture()
def operator(app, db_session):
    from models import Operator
    username = "test_admin"
    raw = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
    op = Operator.query.filter_by(username=username).first()
    if op is None:
        op = Operator(username=username, role="admin", active=True)
        op.set_key(raw)
        db_session.add(op)
        db_session.commit()
    return {"username": username, "key": raw, "role": "admin"}


@pytest.fixture()
def operator_token(app, operator):
    import time
    from crypto_layer import issue_operator_session
    from config import Config
    now = int(time.time())
    return issue_operator_session(
        Config.MASTER_KEY, operator["username"], operator["role"],
        Config.OPERATOR_SESSION_TTL, now)


@pytest.fixture()
def device(app, db_session):
    from werkzeug.security import generate_password_hash
    from crypto_layer import generate_dek, wrap_dek
    from models import Device, DeviceDEKHistory

    device_id = "device_" + secrets.token_hex(6)
    psk = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
    dek = generate_dek()

    d = Device(
        id=device_id,
        psk_hash=generate_password_hash(psk),
        psk_epoch=1,
        wrapped_dek=wrap_dek(dek, device_id, 1),
        dek_epoch=1,
        status="active",
        last_counter=0,
    )
    db_session.add(d)
    db_session.add(DeviceDEKHistory(
        device_id=device_id, epoch=1, wrapped_dek=d.wrapped_dek))
    db_session.commit()

    return {
        "device_id": device_id,
        "psk": psk,
        "dek": dek,
    }


@pytest.fixture()
def routes():
    from crypto_layer import derive_route, derive_header
    from config import Config

    class R:
        def route(self, name):
            return derive_route(Config.ROUTE_SEED, name)

        def header(self, name):
            return derive_header(Config.ROUTE_SEED, name)

    return R()


@pytest.fixture()
def signed_headers(device, routes):
    import time
    import hashlib
    import hmac as _hmac
    from crypto_layer import device_auth_key, sealed_sender_id

    counter_holder = {"n": 0}

    def sign(method: str, path: str, body: bytes = b"") -> dict:
        counter_holder["n"] += 1
        ts = str(int(time.time()))
        counter = str(counter_holder["n"])
        body_hash = hashlib.sha256(body).hexdigest()
        canonical = f"{method}\n{path}\n{ts}\n{counter}\n{body_hash}".encode()
        key = device_auth_key(device["psk"], device["device_id"])
        sig = _hmac.new(key, canonical, hashlib.sha256).hexdigest()
        sealed = sealed_sender_id(device["psk"], device["device_id"],
                                   counter_holder["n"])
        return {
            routes.header("device_id"): device["device_id"],
            routes.header("psk"): device["psk"],
            routes.header("timestamp"): ts,
            routes.header("counter"): counter,
            routes.header("signature"): sig,
            routes.header("sealed_id"): sealed,
            "Content-Type": "application/json",
        }

    return sign
