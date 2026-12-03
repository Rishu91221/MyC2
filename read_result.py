import os
from pathlib import Path

env_path = Path(r"C:\c2\.env.dev")
if env_path.exists():
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())

from app import create_app, _device_dek
from extensions import db
from models import Device, CommandQueue
from ratchet_service import decrypt_from_device

app = create_app()
with app.app_context():
    row = (CommandQueue.query
           .filter(CommandQueue.command != "SLEEP")
           .filter_by(status="acked")
           .order_by(CommandQueue.id.desc())
           .first())
    if row is None:
        print("no non-SLEEP acked rows")
        raise SystemExit(1)

    device = db.session.get(Device, row.device_id)
    if device is None:
        print("device not found:", row.device_id)
        raise SystemExit(1)

    print("id          =", row.id)
    print("device      =", row.device_id)
    print("command     =", row.command)
    print("delivery_id =", row.delivery_id)
    print("command_id  =", row.command_id)
    print("blob length =", len(row.result_blob or ""))

    aad = f"{device.id}|ack|{row.delivery_id}:{row.command_id}".encode()

    dek = _device_dek(device)
    plain = decrypt_from_device(device, dek, row.result_blob, aad=aad)

    if plain is None:
        print("decrypt returned None")
        raise SystemExit(1)

    if isinstance(plain, bytes):
        try:
            plain = plain.decode("utf-8")
        except UnicodeDecodeError:
            plain = repr(plain)

    print("========= PLAINTEXT =========")
    print(plain[:4000])
    if len(plain) > 4000:
        print(f"... ({len(plain) - 4000} more chars)")