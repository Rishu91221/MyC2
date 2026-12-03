import hashlib
import json
import os
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

from flask import Blueprint, abort, jsonify, render_template, request, \
    send_file, url_for
from werkzeug.utils import secure_filename

from dashboard.blueprint import require_role
from extensions import db
from models_extra import BuiltApk

apk_builder_bp = Blueprint("apk_builder", __name__, url_prefix="/ui/build")

_PROJECT_ROOT = Path(__file__).resolve().parent
_ANDROID_ROOT = _PROJECT_ROOT / "android-implant"
_APK_VAR = _PROJECT_ROOT / "var" / "apks"


def _ensure_dirs():
    _APK_VAR.mkdir(parents=True, exist_ok=True)
    (_ANDROID_ROOT / "app" / "src" / "main" / "assets").mkdir(
        parents=True, exist_ok=True)


def _gradle_executable():
    if os.name == "nt":
        c = _ANDROID_ROOT / "gradlew.bat"
        if c.exists():
            return str(c)
        return shutil.which("gradlew.bat") or shutil.which("gradle")
    c = _ANDROID_ROOT / "gradlew"
    if c.exists():
        try:
            os.chmod(str(c), 0o755)
        except Exception:
            pass
        return str(c)
    return shutil.which("gradle")


def _run_build():
    gradle = _gradle_executable()
    if not gradle:
        return None, "Gradle not available on server"
    try:
        proc = subprocess.run(
            [gradle, "assembleRelease"],
            cwd=str(_ANDROID_ROOT),
            capture_output=True, text=True, timeout=1800,
        )
    except subprocess.TimeoutExpired:
        return None, "Gradle build timed out"
    except FileNotFoundError:
        return None, "Gradle not available on server"
    except Exception as exc:
        return None, f"Gradle error: {exc}"
    if proc.returncode != 0:
        return None, (proc.stderr or proc.stdout or "Gradle failed")[-4000:]
    return proc.stdout, None


def _find_apk():
    base = _ANDROID_ROOT / "app" / "build" / "outputs" / "apk" / "release"
    if not base.exists():
        return None
    for f in sorted(base.glob("*.apk")):
        return f
    return None


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


@apk_builder_bp.route("/", methods=["GET"])
@require_role("admin")
def index():
    return render_template("apk_build.html")


@apk_builder_bp.route("/new", methods=["POST"])
@require_role("admin")
def build_new():
    _ensure_dirs()
    device_id = request.form.get("device_id", "").strip()
    app_name = request.form.get("app_name", "Implant").strip() or "Implant"
    package_name = request.form.get("package_name", "com.c2.implant").strip()

    icon_path = None
    icon = request.files.get("icon")
    if icon and icon.filename:
        safe = secure_filename(icon.filename)
        dest = _ANDROID_ROOT / "app" / "src" / "main" / "assets" / safe
        icon.save(str(dest))
        icon_path = str(dest)

    cfg = {
        "device_id": device_id,
        "app_name": app_name,
        "package_name": package_name,
        "icon_path": icon_path,
        "generated_at": datetime.utcnow().isoformat() + "Z",
    }
    ( _ANDROID_ROOT / "app" / "src" / "main" / "assets" / "provisioning_blob.json"
      ).write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    output, error = _run_build()
    if error:
        return jsonify({"status": "error", "error": error}), 503

    apk_src = _find_apk()
    if apk_src is None:
        return jsonify({"status": "error",
                        "error": "Build produced no APK"}), 503

    ts = int(time.time())
    filename = f"{device_id or 'unknown'}-{ts}.apk"
    dest = _APK_VAR / filename
    shutil.copy2(str(apk_src), str(dest))
    digest = _sha256(dest)

    row = BuiltApk(
        device_id=device_id or None,
        filename=filename,
        sha256=digest,
        config_json=json.dumps(cfg),
    )
    db.session.add(row)
    db.session.commit()

    return jsonify({
        "status": "ok",
        "apk_id": row.id,
        "filename": filename,
        "sha256": digest,
        "download_url": url_for("apk_builder.download", apk_id=row.id),
    })


@apk_builder_bp.route("/<int:apk_id>/download", methods=["GET"])
@require_role("admin")
def download(apk_id: int):
    row = db.session.get(BuiltApk, apk_id)
    if row is None:
        abort(404)
    path = _APK_VAR / row.filename
    if not path.exists():
        abort(404)
    row.download_count = (row.download_count or 0) + 1
    db.session.commit()
    return send_file(str(path), as_attachment=True,
                     download_name=row.filename)
