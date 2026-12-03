def test_anchor_and_verify(app):
    from extensions import db
    from models import AuditLog, AuditAnchor
    from merkle_audit import anchor_root, verify_anchor

    for i in range(5):
        db.session.add(AuditLog(
            actor=f"user{i}", actor_type="operator",
            action="test", outcome="success", detail=f"entry {i}"))
    db.session.commit()

    result = anchor_root()
    assert result["status"] == "anchored"
    assert result["entry_id_max"] >= 5

    anchor = AuditAnchor.query.order_by(AuditAnchor.id.desc()).first()
    assert verify_anchor(anchor.id)


def test_verify_detects_tampering(app):
    from extensions import db
    from models import AuditLog, AuditAnchor
    from merkle_audit import anchor_root, verify_anchor

    db.session.add(AuditLog(actor="a", actor_type="op",
                            action="t", outcome="ok", detail="x"))
    db.session.commit()
    anchor_root()
    anchor = AuditAnchor.query.order_by(AuditAnchor.id.desc()).first()

    entry = AuditLog.query.first()
    entry.detail = "tampered"
    db.session.commit()
    assert not verify_anchor(anchor.id)
