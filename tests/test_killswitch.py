def test_kill_switch_revokes_all(app, device):
    from extensions import db
    from models import Device
    from kill_switch import execute_kill_switch

    from werkzeug.security import generate_password_hash
    from crypto_layer import generate_dek, wrap_dek
    d2 = Device(id="device_killtest",
                psk_hash=generate_password_hash("x"),
                wrapped_dek=wrap_dek(generate_dek(), "device_killtest", 1),
                status="active")
    db.session.add(d2)
    db.session.commit()

    result = execute_kill_switch("test")
    assert result["status"] == "killed"
    assert result["devices_revoked"] >= 2

    for d in Device.query.all():
        assert d.status == "revoked"
        assert d.wrapped_dek is None


def test_duress_wipes_keys(app, device):
    from kill_switch import execute_duress
    from models import Device
    result = execute_duress("test")
    assert result["status"] == "ok"
    for d in Device.query.all():
        assert d.wrapped_dek is None
