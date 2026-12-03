#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/var/backups/c2}"
KEEP_DAYS="${KEEP_DAYS:-14}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
KEY_FILE="${C2_BACKUP_KEY_FILE:-/etc/c2/backup.key}"

mkdir -p "$BACKUP_DIR"
if [[ ! -f "$KEY_FILE" ]]; then
    echo "FATAL: $KEY_FILE missing" >&2
    exit 1
fi
KEY_B64="$(cat "$KEY_FILE")"

docker exec c2-postgres pg_dump -U c2 -d c2 -Fc \
    > "$BACKUP_DIR/pg-$STAMP.dump"

docker exec c2-redis redis-cli -a "$REDIS_PASSWORD" --no-auth-warning BGSAVE >/dev/null
sleep 2
docker cp c2-redis:/data/dump.rdb "$BACKUP_DIR/redis-$STAMP.rdb"

tar -C /var/lib/c2 -cf - chunks | zstd -19 -T0 \
    > "$BACKUP_DIR/chunks-$STAMP.tar.zst"

for f in "$BACKUP_DIR"/pg-$STAMP.dump \
         "$BACKUP_DIR"/redis-$STAMP.rdb \
         "$BACKUP_DIR"/chunks-$STAMP.tar.zst; do
    openssl enc -aes-256-cbc -pbkdf2 -iter 200000 \
        -in "$f" -out "$f.enc" \
        -pass "pass:$KEY_B64"
    rm -f "$f"
done

find "$BACKUP_DIR" -type f -mtime +"$KEEP_DAYS" -delete
echo "Done: $STAMP"
