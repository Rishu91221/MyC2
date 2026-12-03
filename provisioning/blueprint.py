"""
Provisioning blueprint.

Public:
  GET  /provision/<token>            — encrypted blob (once)
  GET  /provision/<token>/qr.png     — QR PNG
  GET  /provision/<token>/qr.svg     — QR SVG

Admin (under /ui/provision):
  GET  /ui/provision/                — list
  GET  /ui/provision/new             — create one
  POST /ui/provision/new
  POST /ui/provision/<id>/revoke
  POST /ui/provision/bulk
  POST /ui/provision/purge
"""

from __future__ import annotations

import logging
import base64
import json as _json
from datetime import datetime

from flask import (
    Blueprint, request, jsonify, render_template, g, Response, abort,
)
from sqlalchemy import desc
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from extensions import db
from config import Config
from models import ProvisioningToken
from provisioning.service import (
    create_device, consume_token, revoke_token, purge_expired,
    bulk_create, render_qr_png, render_qr_svg, _bootstrap_key,
)
from dashboard.blueprint import require_role
from validation import valid_device_id, as_int, as_str

logger = logging.getLogger("C2-ProvisioningBP")

provisioning_bp = Blueprint(
    "provisioning", __name__,
    template_folder="templates",
)


@provisioning_bp.route("/provision/<token>", methods=["GET", "POST"])
def provision_fetch(token: str):
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "")
    payload = consume_token(token, ip)
    if payload is None:
        return jsonify({"err": "invalid_or_expired"}), 404
    row = ProvisioningToken.query.filter_by(token=token).first()
    return jsonify({
        "blob": row.blob,
        "nonce": row.nonce,
        "kdf": "hkdf-sha256",
        "alg": "AES-256-GCM",
        "aad": "c2-provision-v1",
    })


@provisioning_bp.route("/provision/<token>/qr.png", methods=["GET"])
def provision_qr_png(token: str):
    row = ProvisioningToken.query.filter_by(token=token).first()
    if row is None or row.consumed_at is not None:
        abort(404)
    if row.expires_at < datetime.utcnow():
        abort(410)
    url = f"{Config.PUBLIC_URL.rstrip('/')}/provision/{token}"
    png = render_qr_png(url)
    return Response(png, mimetype="image/png",
                    headers={"Cache-Control": "no-store"})


@provisioning_bp.route("/provision/<token>/qr.svg", methods=["GET"])
def provision_qr_svg(token: str):
    row = ProvisioningToken.query.filter_by(token=token).first()
    if row is None or row.consumed_at is not None:
        abort(404)
    if row.expires_at < datetime.utcnow():
        abort(410)
    url = f"{Config.PUBLIC_URL.rstrip('/')}/provision/{token}"
    svg = render_qr_svg(url)
    return Response(svg, mimetype="image/svg+xml",
                    headers={"Cache-Control": "no-store"})


@provisioning_bp.route("/ui/provision/", methods=["GET"])
@require_role("admin")
def provision_list():
    rows = ProvisioningToken.query.order_by(
        desc(ProvisioningToken.created_at)).limit(500).all()
    return render_template("provision_list.html", tokens=rows,
                           public_url=Config.PUBLIC_URL)


@provisioning_bp.route("/ui/provision/new", methods=["GET", "POST"])
@require_role("admin")
def provision_new():
    if request.method == "GET":
        return render_template("provision_new.html",
                               public_url=Config.PUBLIC_URL)

    data = request.form if request.form else (request.get_json(silent=True) or {})
    device_id = as_str(data.get("device_id"), 64)
    ttl_hours = as_int(data.get("ttl_hours", 24), 1, 720) or 24
    if not device_id or not valid_device_id(device_id):
        return jsonify({"err": "invalid_device_id"}), 400

    try:
        row, url = create_device(
            device_id,
            created_by=g.operator.username,
            ttl_hours=ttl_hours,
        )
    except ValueError as e:
        return jsonify({"err": str(e)}), 400

    nonce = base64.b64decode(row.nonce)
    ct = base64.b64decode(row.blob)
    pt = AESGCM(_bootstrap_key()).decrypt(nonce, ct, b"c2-provision-v1")
    payload = _json.loads(pt.decode())

    return render_template(
        "provision_show.html",
        device_id=device_id,
        psk=payload["psk"],
        token=row.token,
        url=url,
        expires_at=row.expires_at,
    )


@provisioning_bp.route("/ui/provision/<int:tok_id>", methods=["GET"])
@require_role("admin")
def provision_show(tok_id: int):
    row = db.session.get(ProvisioningToken, tok_id)
    if row is None:
        abort(404)
    url = f"{Config.PUBLIC_URL.rstrip('/')}/provision/{row.token}"
    return render_template("provision_show_existing.html",
                           token=row, url=url)


@provisioning_bp.route("/ui/provision/<int:tok_id>/revoke",
                       methods=["POST"])
@require_role("admin")
def provision_revoke(tok_id: int):
    row = db.session.get(ProvisioningToken, tok_id)
    if row is None:
        abort(404)
    revoke_token(row.token)
    return jsonify({"ok": True})


@provisioning_bp.route("/ui/provision/bulk", methods=["GET", "POST"])
@require_role("admin")
def provision_bulk():
    if request.method == "GET":
        return render_template("provision_bulk.html")

    data = request.get_json(silent=True) or {}
    count = as_int(data.get("count"), 1, 500)
    prefix = as_str(data.get("prefix", "device_"), 32) or "device_"
    if count is None:
        return jsonify({"err": "invalid_count"}), 400

    results = bulk_create(count, prefix=prefix,
                          created_by=g.operator.username)
    return jsonify({
        "ok": True,
        "count": len(results),
        "items": [
            {"device_id": d, "psk": p, "url": u} for d, p, u in results
        ],
    })


@provisioning_bp.route("/ui/provision/purge", methods=["POST"])
@require_role("admin")
def provision_purge():
    n = purge_expired()
    return jsonify({"ok": True, "removed": n})
