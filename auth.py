import hmac
import hashlib
import time
from typing import Optional, Callable
from functools import wraps
from datetime import datetime

from flask import request, g, jsonify
from sqlalchemy import update

from extensions import db
from models import Device, Operator
from crypto_layer import (
    device_auth_key, verify_operator_session, sealed_sender_id,
)
from config import Config
from routes import HEADERS

ROLE_RANK = {"viewer": 1, "operator": 2, "admin": 3}


def _canonical(method: str, path: str, ts: str, counter: str,
               body: bytes) -> bytes:
    body_hash = hashlib.sha256(body).hexdigest()
    return f"{method}\n{path}\n{ts}\n{counter}\n{body_hash}".encode()


def _verify_psk(stored_hash: str, presented: str) -> bool:
    from werkzeug.security import check_password_hash
    try:
        return check_password_hash(stored_hash, presented)
    except Exception:
        return False


def authenticate_device() -> Optional[Device]:
    device_id = request.headers.get(HEADERS["device_id"], "")
    psk = request.headers.get(HEADERS["psk"], "")
    ts = request.headers.get(HEADERS["timestamp"], "")
    counter_s = request.headers.get(HEADERS["counter"], "")
    sig = request.headers.get(HEADERS["signature"], "")
    sealed = request.headers.get(HEADERS["sealed_id"], "")

    if not (device_id and psk and ts and counter_s and sig):
        return None

    try:
        ts_i = int(ts)
        counter_i = int(counter_s)
    except ValueError:
        return None

    if abs(time.time() - ts_i) > Config.REPLAY_WINDOW_SECONDS:
        return None

    device = db.session.get(Device, device_id)
    if device is None or device.status != "active":
        return None

    if not _verify_psk(device.psk_hash, psk):
        return None

    if sealed:
        expected_sealed = sealed_sender_id(psk, device_id, counter_i)
        if not hmac.compare_digest(expected_sealed, sealed):
            return None

    body = request.get_data(cache=True) or b""
    expected = hmac.new(
        device_auth_key(psk, device_id),
        _canonical(request.method, request.path, ts, counter_s, body),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected, sig):
        return None

    res = db.session.execute(
        update(Device)
        .where(Device.id == device_id, Device.last_counter < counter_i)
        .values(last_counter=counter_i)
    )
    if res.rowcount != 1:
        db.session.rollback()
        return None

    db.session.expire(device, ["last_counter"])
    return device


def authenticate_operator(required_role: str = "viewer") -> Optional[Operator]:
    token = request.headers.get(HEADERS["session"], "")
    if not token:
        token = request.cookies.get("c2_op_session", "")
    if not token:
        return None
    data = verify_operator_session(Config.MASTER_KEY, token, int(time.time()))
    if data is None:
        return None
    if ROLE_RANK.get(data.get("role", ""), 0) < ROLE_RANK.get(required_role, 0):
        return None
    op = Operator.query.filter_by(username=data["sub"], active=True).first()
    if op is None:
        return None
    op.last_used_at = datetime.utcnow()
    return op


def require_operator(required_role: str = "viewer") -> Callable:
    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*a, **kw):
            op = authenticate_operator(required_role)
            if op is None:
                return jsonify({"err": "unauthorized"}), 401
            g.operator = op
            return fn(*a, **kw)
        return wrapper
    return decorator


def lock_device_for_update(device_id: str) -> Optional[Device]:
    return (
        db.session.query(Device)
        .filter(Device.id == device_id)
        .with_for_update()
        .first()
    )
