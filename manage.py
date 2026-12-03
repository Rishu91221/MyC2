"""
C2 management CLI.

Usage:
    python manage.py create-operator <username> [viewer|operator|admin]
    python manage.py rotate-operator-key <username>
    python manage.py register-device <device_id>
    python manage.py rotate-device-psk <device_id>
    python manage.py rotate-device-dek <device_id>
    python manage.py reencrypt-loot <device_id>
    python manage.py rotate-master-key
    python manage.py deactivate-device <device_id>
    python manage.py deactivate-operator <username>
    python manage.py audit-anchor
    python manage.py audit-verify <anchor_id>
    python manage.py deadman-init
    python manage.py deadman-reconstruct <share1> <share2> ...
    python manage.py threat-model [json|markdown]
    python manage.py detection-matrix [json|sigma|yara]
"""

import sys
import secrets
import base64
from app import app
from extensions import db
from models import Operator, Device, Loot, DeviceDEKHistory
from validation import valid_operator_username, valid_device_id
from crypto_layer import (
    generate_dek, wrap_dek, unwrap_dek,
    decrypt_loot_raw, encrypt_loot_raw,
)


def _new_key() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()


def cmd_create_operator(username: str, role: str):
    if not valid_operator_username(username):
        sys.exit("invalid username")
    if role not in ("viewer", "operator", "admin"):
        sys.exit("invalid role")
    with app.app_context():
        if Operator.query.filter_by(username=username).first():
            sys.exit("operator already exists")
        raw = _new_key()
        op = Operator(username=username, role=role, active=True)
        op.set_key(raw)
        db.session.add(op)
        db.session.commit()
        print(f"OPERATOR_USERNAME={username}")
        print(f"OPERATOR_KEY={raw}")
        print("Store this in a password manager. Not shown again.")


def cmd_rotate_operator_key(username: str):
    with app.app_context():
        op = Operator.query.filter_by(username=username).first()
        if op is None:
            sys.exit("operator not found")
        raw = _new_key()
        op.set_key(raw)
        db.session.commit()
        print(f"OPERATOR_USERNAME={username}")
        print(f"OPERATOR_KEY={raw}")


def cmd_register_device(device_id: str):
    if not valid_device_id(device_id):
        sys.exit("invalid device id")
    with app.app_context():
        if db.session.get(Device, device_id):
            sys.exit("device already exists")
        from werkzeug.security import generate_password_hash
        psk = _new_key()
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
        db.session.add(d)
        hist = DeviceDEKHistory(device_id=device_id, epoch=1,
                                 wrapped_dek=d.wrapped_dek)
        db.session.add(hist)
        db.session.commit()
        print(f"DEVICE_ID={device_id}")
        print(f"DEVICE_PSK={psk}")


def cmd_rotate_device_psk(device_id: str):
    if not valid_device_id(device_id):
        sys.exit("invalid device id")
    with app.app_context():
        d = db.session.get(Device, device_id)
        if not d:
            sys.exit("device not found")
        from werkzeug.security import generate_password_hash
        from datetime import datetime
        psk = _new_key()
        d.psk_hash = generate_password_hash(psk)
        d.psk_epoch += 1
        d.psk_rotated_at = datetime.utcnow()
        db.session.commit()
        print(f"DEVICE_ID={device_id}")
        print(f"DEVICE_PSK={psk}")


def cmd_rotate_device_dek(device_id: str):
    if not valid_device_id(device_id):
        sys.exit("invalid device id")
    with app.app_context():
        d = db.session.get(Device, device_id)
        if not d:
            sys.exit("device not found")

        if d.wrapped_dek is not None:
            existing = DeviceDEKHistory.query.filter_by(
                device_id=device_id, epoch=d.dek_epoch).first()
            if existing is None:
                db.session.add(DeviceDEKHistory(
                    device_id=device_id, epoch=d.dek_epoch,
                    wrapped_dek=d.wrapped_dek))
            else:
                existing.wrapped_dek = d.wrapped_dek

        new_epoch = d.dek_epoch + 1
        new_dek = generate_dek()
        d.wrapped_dek = wrap_dek(new_dek, device_id, new_epoch)
        d.dek_epoch = new_epoch
        db.session.flush()

        db.session.add(DeviceDEKHistory(
            device_id=device_id, epoch=new_epoch,
            wrapped_dek=d.wrapped_dek))
        db.session.commit()
        print(f"DEVICE_ID={device_id} DEK rotated to epoch {new_epoch}.")


def cmd_reencrypt_loot(device_id: str):
    if not valid_device_id(device_id):
        sys.exit("invalid device id")
    with app.app_context():
        d = db.session.get(Device, device_id)
        if not d:
            sys.exit("device not found")
        if d.wrapped_dek is None:
            sys.exit("device has no active DEK")

        current_dek = unwrap_dek(d.wrapped_dek, device_id, d.dek_epoch)
        rows = Loot.query.filter_by(device_id=device_id).all()
        migrated = skipped = failed = 0

        for row in rows:
            if row.dek_epoch == d.dek_epoch:
                skipped += 1
                continue
            hist = DeviceDEKHistory.query.filter_by(
                device_id=device_id, epoch=row.dek_epoch).first()
            if hist is None:
                failed += 1
                continue
            try:
                old_dek = unwrap_dek(hist.wrapped_dek, device_id, hist.epoch)
            except Exception:
                failed += 1
                continue
            raw = decrypt_loot_raw(old_dek, device_id, row.ciphertext)
            if raw is None:
                failed += 1
                continue
            row.ciphertext = encrypt_loot_raw(current_dek, device_id, raw)
            row.dek_epoch = d.dek_epoch
            migrated += 1

        db.session.commit()
        print(f"Re-encrypted {migrated} loot rows "
              f"(skipped={skipped}, failed={failed}).")


def cmd_rotate_master_key():
    with app.app_context():
        devices = Device.query.all()
        for d in devices:
            if d.wrapped_dek is None:
                continue
            try:
                dek = unwrap_dek(d.wrapped_dek, d.id, d.dek_epoch)
            except Exception as e:
                print(f"WARN: {d.id}: {e}")
                continue
            d.wrapped_dek = wrap_dek(dek, d.id, d.dek_epoch)

        hists = DeviceDEKHistory.query.all()
        for h in hists:
            try:
                dek = unwrap_dek(h.wrapped_dek, h.device_id, h.epoch)
            except Exception:
                continue
            h.wrapped_dek = wrap_dek(dek, h.device_id, h.epoch)

        db.session.commit()
        print(f"Re-wrapped {len(devices)} devices, {len(hists)} epochs.")


def cmd_deactivate_device(device_id: str):
    with app.app_context():
        d = db.session.get(Device, device_id)
        if not d:
            sys.exit("device not found")
        d.status = "disabled"
        db.session.commit()
        print(f"DEVICE_ID={device_id} deactivated.")


def cmd_deactivate_operator(username: str):
    with app.app_context():
        op = Operator.query.filter_by(username=username).first()
        if op is None:
            sys.exit("operator not found")
        op.active = False
        db.session.commit()
        print(f"OPERATOR={username} deactivated.")


def cmd_audit_anchor():
    with app.app_context():
        from merkle_audit import anchor_root
        print(anchor_root())


def cmd_audit_verify(anchor_id: str):
    with app.app_context():
        from merkle_audit import verify_anchor
        print(f"valid={verify_anchor(int(anchor_id))}")


def cmd_deadman_init():
    with app.app_context():
        from shamir import split_secret, commitment, encode_share
        from config import Config
        secret = secrets.token_bytes(32)
        shares = split_secret(secret, Config.DEADMAN_THRESHOLD,
                              Config.DEADMAN_TOTAL_SHARES)
        commit = commitment(secret)
        print(f"C2_DEADMAN_COMMITMENT={base64.b64encode(commit).decode()}")
        for x, s in shares:
            print(f"SHARE_{x}={encode_share(x, s)}")


def cmd_deadman_reconstruct(*share_tokens):
    with app.app_context():
        from shamir import decode_share, reconstruct_secret, verify_reconstruction
        from config import Config
        shares = [decode_share(t) for t in share_tokens]
        secret = reconstruct_secret(shares)
        ok = verify_reconstruction(secret, Config.DEADMAN_COMMITMENT)
        print(f"reconstruction_valid={ok}")


def cmd_threat_model(fmt: str = "markdown"):
    from threat_model import generate_threat_model
    print(generate_threat_model(fmt))


def cmd_detection_matrix(fmt: str = "json"):
    from detection_matrix import generate_matrix
    print(generate_matrix(fmt))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    cmd = sys.argv[1]
    if cmd == "create-operator":
        cmd_create_operator(sys.argv[2],
                            sys.argv[3] if len(sys.argv) > 3 else "operator")
    elif cmd == "rotate-operator-key":
        cmd_rotate_operator_key(sys.argv[2])
    elif cmd == "register-device":
        cmd_register_device(sys.argv[2])
    elif cmd == "rotate-device-psk":
        cmd_rotate_device_psk(sys.argv[2])
    elif cmd == "rotate-device-dek":
        cmd_rotate_device_dek(sys.argv[2])
    elif cmd == "reencrypt-loot":
        cmd_reencrypt_loot(sys.argv[2])
    elif cmd == "rotate-master-key":
        cmd_rotate_master_key()
    elif cmd == "deactivate-device":
        cmd_deactivate_device(sys.argv[2])
    elif cmd == "deactivate-operator":
        cmd_deactivate_operator(sys.argv[2])
    elif cmd == "audit-anchor":
        cmd_audit_anchor()
    elif cmd == "audit-verify":
        cmd_audit_verify(sys.argv[2])
    elif cmd == "deadman-init":
        cmd_deadman_init()
    elif cmd == "deadman-reconstruct":
        cmd_deadman_reconstruct(*sys.argv[2:])
    elif cmd == "threat-model":
        cmd_threat_model(sys.argv[2] if len(sys.argv) > 2 else "markdown")
    elif cmd == "detection-matrix":
        cmd_detection_matrix(sys.argv[2] if len(sys.argv) > 2 else "json")
    else:
        sys.exit(f"unknown command: {cmd}")
