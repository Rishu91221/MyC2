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

from app import create_app
from extensions import db
from models import CommandQueue

app = create_app()
with app.app_context():
    row = (CommandQueue.query
           .filter_by(status="acked")
           .order_by(CommandQueue.id.desc())
           .first())
    print("device_id    =", row.device_id)
    print("delivery_id  =", row.delivery_id)
    print("command_id   =", row.command_id)
    aad = f"{row.device_id}|ack|{row.delivery_id}:{row.command_id}"
    print("server AAD   =", aad)
    print("server AAD hex =", aad.encode().hex())