#!/usr/bin/env bash
set -euo pipefail

if [[ "${RUN_MIGRATIONS:-0}" == "1" ]]; then
    echo "==> Running migrations"
    flask db upgrade
fi

exec "$@"
