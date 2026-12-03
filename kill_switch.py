import os
import logging
from datetime import datetime

from extensions import db
from models import Device, Operator, DeadmanState
from models_ratchet import DeviceRatchetState
from audit import audit

logger = logging.getLogger("C2-KillSwitch")


def execute_kill_switch(actor: str) -> dict:
    now = datetime.utcnow()
    devices = Device.query.all()
    for d in devices:
        d.status = "revoked"
        d.wrapped_dek = None
        d.last_seen = now
    DeviceRatchetState.query.delete()
    Operator.query.update({"active": False})
    DeadmanState.query.update({"armed": False})
    db.session.commit()
    audit(actor, "system", "kill_switch", "success",
          detail=f"devices={len(devices)}")
    db.session.commit()
    logger.critical("KILL SWITCH EXECUTED by %s", actor)
    return {"status": "killed", "devices_revoked": len(devices)}


def execute_duress(actor: str) -> dict:
    Device.query.update({"wrapped_dek": None})
    DeviceRatchetState.query.delete()
    db.session.commit()

    audit(actor, "operator", "duress", "success", detail="keys_wiped")
    db.session.commit()
    logger.critical("DURESS MODE TRIGGERED by %s", actor)
    return {"status": "ok", "message": "operation completed"}
