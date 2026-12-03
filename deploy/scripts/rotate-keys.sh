#!/usr/bin/env bash
set -euo pipefail

docker exec c2-postgres pg_dump -U c2 -d c2 -Fc > /tmp/pre-rotate.dump

NEW_KEY="$(openssl rand -base64 32)"
echo "NEW_MASTER_KEY=$NEW_KEY" > /tmp/new-master-key.txt

docker compose -f deploy/docker-compose.yml run --rm \
    -e C2_MASTER_KEY="$NEW_KEY" \
    app python manage.py rotate-master-key

sed -i.bak "s|^C2_MASTER_KEY=.*|C2_MASTER_KEY=$NEW_KEY|" deploy/.env.prod
docker compose -f deploy/docker-compose.yml up -d app worker beat

echo "New key saved to /tmp/new-master-key.txt"
