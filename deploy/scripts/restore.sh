#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
    echo "usage: $0 <stamp e.g. 20260101T030000Z>" >&2
    exit 1
fi
STAMP="$1"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/c2}"
KEY_B64="$(cat "${C2_BACKUP_KEY_FILE:-/etc/c2/backup.key}")"

decrypt() {
    openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 \
        -in "$1" -out "$2" -pass "pass:$KEY_B64"
}

decrypt "$BACKUP_DIR/pg-$STAMP.dump.enc" "/tmp/pg.dump"
decrypt "$BACKUP_DIR/redis-$STAMP.rdb.enc" "/tmp/redis.rdb"
decrypt "$BACKUP_DIR/chunks-$STAMP.tar.zst.enc" "/tmp/chunks.tar.zst"

docker compose -f deploy/docker-compose.yml stop app worker beat
docker exec -i c2-postgres pg_restore -U c2 -d c2 --clean --if-exists < /tmp/pg.dump
docker cp /tmp/redis.rdb c2-redis:/data/dump.rdb
docker restart c2-redis
tar -C / -xf /tmp/chunks.tar.zst
docker compose -f deploy/docker-compose.yml start app worker beat

rm -f /tmp/pg.dump /tmp/redis.rdb /tmp/chunks.tar.zst
echo "Restore complete"
