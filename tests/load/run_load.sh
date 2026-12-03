#!/usr/bin/env bash
set -euo pipefail
N="${1:-100}"
HOST="${2:-http://localhost:8080}"
export C2_PUBLIC_URL="$HOST"
python manage_provision.py bulk "$N" > /tmp/bulk.txt
python - <<'PY'
import json
devices = []
cur = {}
for line in open("/tmp/bulk.txt"):
    line = line.strip()
    if line.startswith("DEVICE_ID="):
        cur["device_id"] = line.split("=", 1)[1]
    elif line.startswith("DEVICE_PSK="):
        cur["psk"] = line.split("=", 1)[1]
    elif line.startswith("PROVISIONING_URL="):
        devices.append(cur)
        cur = {}
json.dump(devices, open("/tmp/devices.json", "w"))
print(f"wrote {len(devices)} devices")
PY
export C2_LOAD_DEVICES="$(cat /tmp/devices.json)"
export C2_ROUTE_SEED="$(python -c 'from config import Config; import base64; print(base64.b64encode(Config.ROUTE_SEED).decode())')"
locust -f tests/load/locustfile.py --host="$HOST" \
    --headless -u "$N" -r 10 -t 5m --html /tmp/load_report.html
