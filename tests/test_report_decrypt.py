from tests.mock import MockImplant
from config import Config


def test_report_and_decrypt(client, device):
    imp = MockImplant(client, Config.ROUTE_SEED, device["device_id"],
                      device["psk"], device["dek"])
    imp.handshake()
    r = imp.report("generic_loot", b"hello loot")
    assert r["status"] == "received"

    from models import Loot
    row = Loot.query.filter_by(device_id=device["device_id"]).first()
    assert row is not None
    assert row.size_bytes == len(b"hello loot")

    from celery_app import decrypt_loot_task
    result = decrypt_loot_task(row.id)
    assert result["integrity_ok"] is True
    assert result["content"] == "hello loot"


def test_report_bad_ciphertext(client, device):
    import base64
    from tests.mock.implant import MockImplant

    imp = MockImplant(client, Config.ROUTE_SEED, device["device_id"],
                      device["psk"], device["dek"])
    imp.handshake()
    r = imp._post("report", {
        "type": "generic_loot",
        "data": base64.b64encode(b"garbage").decode(),
        "compressed": False,
    })
    assert r.status_code == 400
