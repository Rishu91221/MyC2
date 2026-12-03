from datetime import datetime
from extensions import db


class DeviceRatchetState(db.Model):
    __tablename__ = "device_ratchet_state"
    device_id = db.Column(db.String(64), db.ForeignKey("devices.id"),
                          primary_key=True)
    state_ciphertext = db.Column(db.Text, nullable=False)
    version = db.Column(db.Integer, default=1, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow,
                           onupdate=datetime.utcnow, nullable=False)
    last_remote_dh_pub = db.Column(db.String(64), nullable=True)


class AttestationRecord(db.Model):
    __tablename__ = "attestation_records"
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.id"),
                          index=True, nullable=False)
    provider = db.Column(db.String(32), nullable=False)
    valid = db.Column(db.Boolean, nullable=False)
    device_integrity = db.Column(db.String(128), nullable=True)
    app_integrity = db.Column(db.String(64), nullable=True)
    account_details = db.Column(db.String(64), nullable=True)
    nonce = db.Column(db.String(128), nullable=True)
    reason = db.Column(db.String(128), nullable=True)
    verified_at = db.Column(db.DateTime, default=datetime.utcnow,
                            index=True, nullable=False)
