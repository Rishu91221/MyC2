"""
Provisioning CLI.

Usage:
    python manage_provision.py new <device_id> [--ttl 24]
    python manage_provision.py bulk <count> [--prefix device_]
    python manage_provision.py purge
    python manage_provision.py export-bootstrap-key
"""

import sys
import json
import base64
from app import app
from extensions import db
from config import Config


def cmd_new(device_id: str, ttl: int):
    from provisioning.service import create_device
    with app.app_context():
        try:
            row, url = create_device(device_id, created_by="cli",
                                     ttl_hours=ttl)
        except ValueError as e:
            sys.exit(str(e))
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from provisioning.service import _bootstrap_key
        nonce = base64.b64decode(row.nonce)
        ct = base64.b64decode(row.blob)
        pt = AESGCM(_bootstrap_key()).decrypt(nonce, ct, b"c2-provision-v1")
        payload = json.loads(pt.decode())
        print(f"DEVICE_ID={device_id}")
        print(f"DEVICE_PSK={payload['psk']}")
        print(f"PROVISIONING_URL={url}")
        print(f"EXPIRES={row.expires_at}")


def cmd_bulk(count: int, prefix: str):
    from provisioning.service import bulk_create
    with app.app_context():
        results = bulk_create(count, prefix=prefix, created_by="cli")
        for d, p, u in results:
            print(f"DEVICE_ID={d}")
            print(f"DEVICE_PSK={p}")
            print(f"PROVISIONING_URL={u}")
        print(f"# {len(results)} devices created")


def cmd_purge():
    from provisioning.service import purge_expired
    with app.app_context():
        n = purge_expired()
        print(f"purged={n}")


def cmd_export_bootstrap_key():
    from provisioning.service import _bootstrap_key
    with app.app_context():
        print(base64.b64encode(_bootstrap_key()).decode())


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    cmd = sys.argv[1]
    if cmd == "new":
        ttl = 24
        if "--ttl" in sys.argv:
            ttl = int(sys.argv[sys.argv.index("--ttl") + 1])
        cmd_new(sys.argv[2], ttl)
    elif cmd == "bulk":
        prefix = "device_"
        if "--prefix" in sys.argv:
            prefix = sys.argv[sys.argv.index("--prefix") + 1]
        cmd_bulk(int(sys.argv[2]), prefix)
    elif cmd == "purge":
        cmd_purge()
    elif cmd == "export-bootstrap-key":
        cmd_export_bootstrap_key()
    else:
        sys.exit(f"unknown command: {cmd}")
