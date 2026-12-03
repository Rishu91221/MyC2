#!/usr/bin/env bash
set -euo pipefail

STATUS=0
check() {
    if curl -fsS -m 5 "$2" >/dev/null; then
        echo "OK   $1"
    else
        echo "FAIL $1"
        STATUS=1
    fi
}

check "app /healthz" "http://127.0.0.1:8080/healthz"
check "prometheus" "http://127.0.0.1:9090/-/healthy"
check "grafana" "http://127.0.0.1:3000/api/health"

exit $STATUS
