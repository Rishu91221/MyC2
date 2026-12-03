# Deployment

## Quick start

    cd deploy
    cp .env.prod .env.prod.bak
    # edit .env.prod: replace REPLACE_* values with real secrets
    docker network create c2net 2>/dev/null || true
    docker compose -f docker-compose.yml up -d postgres redis
    sleep 5
    docker compose -f docker-compose.yml run --rm app flask db upgrade
    docker compose -f docker-compose.yml run --rm app \
        python manage.py create-operator admin admin
    docker compose -f docker-compose.yml up -d
    docker compose -f docker-compose.monitoring.yml up -d

## TLS

    docker run --rm \
      -v "$PWD/certbot/conf:/etc/letsencrypt" \
      -v "$PWD/certbot/www:/var/www/certbot" \
      -p 80:80 \
      certbot/certbot certonly --standalone \
        -d c2.example.com --email ops@example.com --agree-tos --no-eff-email

Then edit nginx/conf.d/c2.conf to match your domain and restart nginx.
