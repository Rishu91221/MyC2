from datetime import datetime

from extensions import db


class DeviceGroup(db.Model):
    __tablename__ = "device_groups"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class DeviceGroupMembership(db.Model):
    __tablename__ = "device_group_memberships"
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.id"),
                          nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey("device_groups.id"),
                         nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    __table_args__ = (
        db.UniqueConstraint("device_id", "group_id",
                            name="uq_group_membership"),
    )


class OperatorNote(db.Model):
    __tablename__ = "operator_notes"
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.id"),
                          nullable=False)
    operator = db.Column(db.String(64), nullable=True)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class ScheduledCommand(db.Model):
    __tablename__ = "scheduled_commands"
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.id"),
                          nullable=False)
    command = db.Column(db.Text, nullable=False)
    cron_expr = db.Column(db.String(128), nullable=False)
    next_run_at = db.Column(db.DateTime, nullable=True)
    last_run_at = db.Column(db.DateTime, nullable=True)
    enabled = db.Column(db.Boolean, default=True, nullable=False)
    created_by = db.Column(db.String(64), nullable=True)


class BuiltApk(db.Model):
    __tablename__ = "built_apks"
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.id"),
                          nullable=True)
    filename = db.Column(db.String(256), nullable=False)
    sha256 = db.Column(db.String(64), nullable=False)
    config_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    created_by = db.Column(db.String(64), nullable=True)
    download_count = db.Column(db.Integer, default=0, nullable=False)


class Detection(db.Model):
    __tablename__ = "detections"
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.id"),
                          nullable=False)
    kind = db.Column(db.String(64), nullable=False)
    detail = db.Column(db.Text, nullable=True)
    severity = db.Column(db.String(32), default="info", nullable=False)
    detected_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
