import uuid

from tests.mock import MockImplant
from config import Config


def test_full_lifecycle(client, device):
    imp = MockImplant(client, Config.ROUTE_SEED, device["device_id"],
                      device["psk"], device["dek"])
    hs = imp.handshake()
    assert hs["protocol_version"] in (3, 4)

    data = imp.poll()
    assert imp.decrypt_command(data) == "SLEEP"

    from extensions import db
    from models import CommandQueue
    entry = CommandQueue(
        device_id=device["device_id"],
        command_id=str(uuid.uuid4()),
        command="whoami",
        status="queued",
    )
    db.session.add(entry)
    db.session.commit()

    data = imp.poll()
    assert imp.decrypt_command(data) == "whoami"

    ack = imp.ack(data["delivery_id"], data["command_id"],
                  "ok", "root",
                  ratchet_seq=data.get("ratchet_seq", 0))
    assert ack["status"] == "acked"

    resp = imp.report("generic_loot", b"secret data")
    assert resp["status"] == "received"

    from models import Loot
    from celery_app import decrypt_loot_task
    row = Loot.query.filter_by(device_id=device["device_id"]).first()
    result = decrypt_loot_task(row.id)
    assert result["integrity_ok"]
    assert result["content"] == "secret data"

    from models import AuditLog
    actions = {a.action for a in AuditLog.query.all()}
    assert "handshake" in actions
    assert "ack" in actions
    assert "report" in actions
