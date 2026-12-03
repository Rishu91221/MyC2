from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import db


class Device(db.Model):
    __tablename__ = "devices"
    id = db.Column(db.String(64), primary_key=True)
    psk_hash = db.Column(db.String(255), nullable=False)
    psk_epoch = db.Column(db.Integer, default=1, nullable=False)
    psk_rotated_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    wrapped_dek = db.Column(db.LargeBinary, nullable=True)
    dek_epoch = db.Column(db.Integer, default=1, nullable=False)
    last_seen = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    last_counter = db.Column(db.BigInteger, default=0, nullable=False)
    ratchet_srv2dev = db.Column(db.Integer, default=0, nullable=False)
    ratchet_dev2srv = db.Column(db.Integer, default=0, nullable=False)
    status = db.Column(db.String(20), default="active", index=True)
    protocol_version = db.Column(db.Integer, default=3, nullable=False)
    capabilities = db.Column(db.Text, nullable=True)
    beacon_interval = db.Column(db.Integer, default=60, nullable=False)
    attestation_blob = db.Column(db.Text, nullable=True)
    attestation_verified_at = db.Column(db.DateTime, nullable=True)


class DeviceDEKHistory(db.Model):
    __tablename__ = "device_dek_history"
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.id"),
                          index=True, nullable=False)
    epoch = db.Column(db.Integer, nullable=False)
    wrapped_dek = db.Column(db.LargeBinary, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    retired_at = db.Column(db.DateTime, nullable=True)
    __table_args__ = (db.UniqueConstraint("device_id", "epoch",
                                          name="uq_dek_device_epoch"),)


class CommandQueue(db.Model):
    __tablename__ = "command_queue"
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.id"),
                          index=True, nullable=False)
    command_id = db.Column(db.String(36), nullable=False, index=True)
    delivery_id = db.Column(db.String(36), nullable=True, index=True)
    command = db.Column(db.Text, nullable=False)
    ratchet_seq = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(16), default="queued", index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    delivered_at = db.Column(db.DateTime, nullable=True)
    acked_at = db.Column(db.DateTime, nullable=True)
    expires_at = db.Column(db.DateTime, nullable=True, index=True)
    result_blob = db.Column(db.Text, nullable=True)
    result_status = db.Column(db.String(32), nullable=True)


class Loot(db.Model):
    __tablename__ = "loot"
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.id"), index=True)
    data_type = db.Column(db.String(50), index=True)
    ciphertext = db.Column(db.Text, nullable=False)
    content_sha256 = db.Column(db.String(64), nullable=False)
    size_bytes = db.Column(db.Integer, nullable=False)
    dek_epoch = db.Column(db.Integer, default=1, nullable=False)
    compressed = db.Column(db.Boolean, default=False, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    __table_args__ = (db.Index("ix_loot_device_ts_id",
                                "device_id", "timestamp", "id"),)


class ChunkSession(db.Model):
    __tablename__ = "chunk_sessions"
    id = db.Column(db.String(36), primary_key=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.id"), index=True)
    data_type = db.Column(db.String(50), nullable=False)
    total_size = db.Column(db.Integer, nullable=False)
    received_size = db.Column(db.Integer, default=0, nullable=False)
    status = db.Column(db.String(16), default="open", index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    expires_at = db.Column(db.DateTime, nullable=True, index=True)
    buffer_path = db.Column(db.String(255), nullable=True)
    compressed = db.Column(db.Boolean, default=False, nullable=False)


class Operator(db.Model):
    __tablename__ = "operators"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    key_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="operator", nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    key_rotated_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    key_expires_at = db.Column(db.DateTime, nullable=True)
    last_used_at = db.Column(db.DateTime, nullable=True)

    def set_key(self, raw_key: str) -> None:
        self.key_hash = generate_password_hash(raw_key)
        self.key_rotated_at = datetime.utcnow()

    def verify_key(self, raw_key: str) -> bool:
        return check_password_hash(self.key_hash, raw_key)


class AuditLog(db.Model):
    __tablename__ = "audit_log"
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    actor = db.Column(db.String(64), index=True)
    actor_type = db.Column(db.String(16))
    action = db.Column(db.String(64), index=True)
    target = db.Column(db.String(128), nullable=True)
    outcome = db.Column(db.String(16))
    detail = db.Column(db.String(512), nullable=True)
    request_id = db.Column(db.String(36), nullable=True, index=True)


class AuditAnchor(db.Model):
    __tablename__ = "audit_anchors"
    id = db.Column(db.Integer, primary_key=True)
    entry_id_max = db.Column(db.Integer, nullable=False, index=True)
    root_hex = db.Column(db.String(64), nullable=False)
    signature = db.Column(db.String(128), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)


class DeadmanState(db.Model):
    __tablename__ = "deadman_state"
    id = db.Column(db.Integer, primary_key=True)
    last_heartbeat = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    armed = db.Column(db.Boolean, default=False, nullable=False)
    shares_used = db.Column(db.Integer, default=0, nullable=False)


class DecryptJob(db.Model):
    __tablename__ = "decrypt_jobs"
    id = db.Column(db.String(36), primary_key=True)
    operator = db.Column(db.String(64), index=True)
    loot_id = db.Column(db.Integer, index=True)
    status = db.Column(db.String(16), default="pending", index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    error = db.Column(db.String(255), nullable=True)


class ProvisioningToken(db.Model):
    __tablename__ = "provisioning_tokens"
    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(64), unique=True, nullable=False, index=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.id"),
                          index=True, nullable=False)
    blob = db.Column(db.Text, nullable=False)
    nonce = db.Column(db.String(32), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    consumed_at = db.Column(db.DateTime, nullable=True)
    consumed_by_ip = db.Column(db.String(64), nullable=True)
    created_by = db.Column(db.String(64), nullable=True)


class WebAuthnCredential(db.Model):
    __tablename__ = "webauthn_credentials"
    id = db.Column(db.Integer, primary_key=True)
    operator = db.Column(db.String(64), db.ForeignKey("operators.username"),
                         index=True, nullable=False)
    credential_id = db.Column(db.String(512), unique=True, nullable=False,
                              index=True)
    public_key = db.Column(db.Text, nullable=False)
    sign_count = db.Column(db.Integer, default=0, nullable=False)
    aaguid = db.Column(db.String(64), nullable=True)
    transports = db.Column(db.String(128), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    last_used_at = db.Column(db.DateTime, nullable=True)
    name = db.Column(db.String(64), nullable=True)
