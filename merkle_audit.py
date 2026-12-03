import hashlib
import hmac
import json
import base64
import logging
from datetime import datetime

from extensions import db
from config import Config

logger = logging.getLogger("C2-MerkleAudit")


def _leaf_hash(entry_id: int, payload: str) -> bytes:
    return hashlib.sha256(f"{entry_id}|{payload}".encode()).digest()


def _pair_hash(a: bytes, b: bytes) -> bytes:
    return hashlib.sha256(a + b).digest()


def _merkle_root(leaves: list) -> bytes:
    if not leaves:
        return hashlib.sha256(b"").digest()
    level = leaves[:]
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            if i + 1 < len(level):
                nxt.append(_pair_hash(level[i], level[i + 1]))
            else:
                nxt.append(level[i])
        level = nxt
    return level[0]


def compute_root_up_to(entry_id_max: int) -> bytes:
    from models import AuditLog
    rows = (
        AuditLog.query
        .filter(AuditLog.id <= entry_id_max)
        .order_by(AuditLog.id.asc())
        .all()
    )
    leaves = [
        _leaf_hash(r.id, json.dumps({
            "ts": r.timestamp.isoformat() if r.timestamp else "",
            "actor": r.actor, "actor_type": r.actor_type,
            "action": r.action, "target": r.target, "outcome": r.outcome,
            "detail": r.detail, "request_id": r.request_id,
        }, sort_keys=True))
        for r in rows
    ]
    return _merkle_root(leaves)


def anchor_root() -> dict:
    from models import AuditLog, AuditAnchor
    last = AuditAnchor.query.order_by(AuditAnchor.id.desc()).first()
    start_id = (last.entry_id_max + 1) if last else 1
    max_row = db.session.query(db.func.max(AuditLog.id)).scalar() or 0
    if max_row < start_id:
        return {"status": "no_new_entries"}

    root = compute_root_up_to(max_row)
    sig = hmac.new(Config.AUDIT_SIGN_KEY, root, hashlib.sha256).digest()
    anchor = AuditAnchor(
        entry_id_max=max_row, root_hex=root.hex(),
        signature=base64.b64encode(sig).decode(),
        created_at=datetime.utcnow(),
    )
    db.session.add(anchor)
    db.session.commit()
    logger.info("Anchored audit root up to entry %d", max_row)
    return {"status": "anchored", "entry_id_max": max_row,
            "root": root.hex(), "signature": base64.b64encode(sig).decode()}


def verify_anchor(anchor_id: int) -> bool:
    from models import AuditAnchor
    a = db.session.get(AuditAnchor, anchor_id)
    if a is None:
        return False
    root = compute_root_up_to(a.entry_id_max)
    if root.hex() != a.root_hex:
        return False
    expected = hmac.new(Config.AUDIT_SIGN_KEY, root, hashlib.sha256).digest()
    return hmac.compare_digest(base64.b64encode(expected).decode(),
                               a.signature)
