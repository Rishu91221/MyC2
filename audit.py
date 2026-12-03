from flask import g
from extensions import db
from models import AuditLog


def audit(actor: str, actor_type: str, action: str, outcome: str,
          target: str = None, detail: str = None) -> None:
    entry = AuditLog(
        actor=(actor or "unknown")[:64],
        actor_type=actor_type,
        action=action[:64],
        target=(target or "")[:128] or None,
        outcome=outcome,
        detail=(detail or "")[:512] or None,
        request_id=getattr(g, "request_id", None),
    )
    db.session.add(entry)
