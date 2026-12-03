from flask import Blueprint, render_template

from dashboard.blueprint import require_role

viewers_bp = Blueprint("viewers", __name__, url_prefix="/ui/dev")


def _viewer(template, title):
    @require_role("operator")
    def _inner(device_id: str):
        return render_template(template, device_id=device_id,
                               viewer_title=title)
    return _inner


@require_role("admin")
def _detections():
    from models_extra import Detection
    rows = Detection.query.order_by(Detection.detected_at.desc()).limit(500).all()
    return render_template("detections.html", detections=rows)


viewers_bp.add_url_rule("/<device_id>/files", "files",
                        _viewer("files.html", "Files"))
viewers_bp.add_url_rule("/<device_id>/sms", "sms",
                        _viewer("sms.html", "SMS"))
viewers_bp.add_url_rule("/<device_id>/contacts", "contacts",
                        _viewer("contacts.html", "Contacts"))
viewers_bp.add_url_rule("/<device_id>/calls", "calls",
                        _viewer("calls.html", "Call Log"))
viewers_bp.add_url_rule("/<device_id>/keylog", "keylog",
                        _viewer("keylog.html", "Keylog"))
viewers_bp.add_url_rule("/<device_id>/screen", "screen",
                        _viewer("screen.html", "Screen"))
viewers_bp.add_url_rule("/<device_id>/camera", "camera",
                        _viewer("camera.html", "Camera"))
viewers_bp.add_url_rule("/<device_id>/mic", "mic",
                        _viewer("mic.html", "Microphone"))
viewers_bp.add_url_rule("/detections", "detections", _detections)