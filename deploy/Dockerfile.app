FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential libpq-dev libssl-dev libffi-dev pkg-config \
        curl tini \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd -r c2 && useradd -r -g c2 -d /app -s /sbin/nologin c2

WORKDIR /app
COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY . .
RUN mkdir -p /var/lib/c2/chunks /var/log/c2 \
    && chown -R c2:c2 /app /var/lib/c2 /var/log/c2

USER c2
EXPOSE 8080

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["gunicorn", "-c", "gunicorn.conf.py", "app:app"]
