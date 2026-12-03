import io
p = r"C:\\c2\\dashboard_viewers.py"
t = open(p, encoding="utf-8").read()
tail = "@require_role("admin")\ndef _detections():\n    from models_extra import Detection\n    rows = Detection.query.order_by(Detection.detected_at.desc()).limit(500).all()\n    return render_template("detections.html", detections=rows)\n"
assert tail in t, "tail not found"
t = t.replace(tail, "", 1)
anchor = "viewers_bp.add_url_rule("/<device_id>/files", "files","
assert anchor in t, "anchor not found"
t = t.replace(anchor, tail + "\n" + anchor, 1)
open(p, "w", encoding="utf-8").write(t)
print("reordered")
