import uuid

from tests.mock import MockImplant


def test_poll_returns_sleep_when_idle(client, device):
    from config import Config
    imp = MockImplant(client, Config.ROUTE_SEED, device["device_id"],
                      device["psk"], device["dek"])
    imp.handshake()
    data = imp.poll()
    assert imp.decrypt_command(data) == "SLEEP"


def test_queued_command_delivered(client, device):
    from extensions import db
    from models import CommandQueue
    from config import Config

    entry = CommandQueue(
        device_id=device["device_id"],
        command_id=str(uuid.uuid4()),
        command="whoami",
        status="queued",
    )
    db.session.add(entry)
    db.session.commit()

    imp = MockImplant(client, Config.ROUTE_SEED, device["device_id"],
                      device["psk"], device["dek"])
    imp.handshake()
    data = imp.poll()
    assert imp.decrypt_command(data) == "whoami"

    ack = imp.ack(data["delivery_id"], data["command_id"],
                  "ok", "root",
                  ratchet_seq=data.get("ratchet_seq", 0))
    assert ack["status"] == "acked"

    db.session.refresh(entry)
    assert entry.status == "acked"
    assert entry.result_blob == "root"


def test_ack_wrong_ids(client, device):
    import uuid as _uuid
    from extensions import db
    from models import CommandQueue
    from config import Config

    entry = CommandQueue(
        device_id=device["device_id"],
        command_id=str(_uuid.uuid4()),
        command="cmd",
        status="queued",
    )
    db.session.add(entry)
    db.session.commit()

    imp = MockImplant(client, Config.ROUTE_SEED, device["device_id"],
                      device["psk"], device["dek"])
    imp.handshake()
    data = imp.poll()
    imp.decrypt_command(data)

    bad = str(_uuid.uuid4())
    r = imp._post("ack", {
        "delivery_id": data["delivery_id"],
        "command_id": bad,
        "result_status": "ok",
        "result": "",
        "ratchet_seq": 0,
    })
    assert r.status_code == 409
