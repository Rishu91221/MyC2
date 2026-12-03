"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-01-01 00:00:00
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "devices",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("psk_hash", sa.String(255), nullable=False),
        sa.Column("psk_epoch", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("psk_rotated_at", sa.DateTime(), nullable=True),
        sa.Column("wrapped_dek", sa.LargeBinary(), nullable=True),
        sa.Column("dek_epoch", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("last_seen", sa.DateTime(), nullable=True),
        sa.Column("last_counter", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("ratchet_srv2dev", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ratchet_dev2srv", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(20), nullable=True, server_default="active"),
        sa.Column("protocol_version", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("capabilities", sa.Text(), nullable=True),
        sa.Column("beacon_interval", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("attestation_blob", sa.Text(), nullable=True),
        sa.Column("attestation_verified_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_devices_last_seen", "devices", ["last_seen"])
    op.create_index("ix_devices_status", "devices", ["status"])

    op.create_table(
        "device_dek_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("device_id", sa.String(64), sa.ForeignKey("devices.id"), nullable=False),
        sa.Column("epoch", sa.Integer(), nullable=False),
        sa.Column("wrapped_dek", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("retired_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("device_id", "epoch", name="uq_dek_device_epoch"),
    )
    op.create_index("ix_device_dek_history_device_id",
                    "device_dek_history", ["device_id"])

    op.create_table(
        "command_queue",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("device_id", sa.String(64), sa.ForeignKey("devices.id"), nullable=False),
        sa.Column("command_id", sa.String(36), nullable=False),
        sa.Column("delivery_id", sa.String(36), nullable=True),
        sa.Column("command", sa.Text(), nullable=False),
        sa.Column("ratchet_seq", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(16), server_default="queued"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("delivered_at", sa.DateTime(), nullable=True),
        sa.Column("acked_at", sa.DateTime(), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.Column("result_blob", sa.Text(), nullable=True),
        sa.Column("result_status", sa.String(32), nullable=True),
    )
    for c in ["device_id", "command_id", "delivery_id", "status",
              "created_at", "expires_at"]:
        op.create_index(f"ix_command_queue_{c}", "command_queue", [c])

    op.create_table(
        "loot",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("device_id", sa.String(64), sa.ForeignKey("devices.id")),
        sa.Column("data_type", sa.String(50)),
        sa.Column("ciphertext", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("dek_epoch", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("compressed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("timestamp", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_loot_device_id", "loot", ["device_id"])
    op.create_index("ix_loot_data_type", "loot", ["data_type"])
    op.create_index("ix_loot_timestamp", "loot", ["timestamp"])
    op.create_index("ix_loot_device_ts_id", "loot",
                    ["device_id", "timestamp", "id"])

    op.create_table(
        "chunk_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("device_id", sa.String(64), sa.ForeignKey("devices.id")),
        sa.Column("data_type", sa.String(50), nullable=False),
        sa.Column("total_size", sa.Integer(), nullable=False),
        sa.Column("received_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(16), server_default="open"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.Column("buffer_path", sa.String(255), nullable=True),
        sa.Column("compressed", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    for c in ["device_id", "status", "expires_at"]:
        op.create_index(f"ix_chunk_sessions_{c}", "chunk_sessions", [c])

    op.create_table(
        "operators",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(64), unique=True, nullable=False),
        sa.Column("key_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="operator"),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("key_rotated_at", sa.DateTime(), nullable=True),
        sa.Column("key_expires_at", sa.DateTime(), nullable=True),
        sa.Column("last_used_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_operators_username", "operators", ["username"])

    op.create_table(
        "audit_log",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("timestamp", sa.DateTime(), nullable=True),
        sa.Column("actor", sa.String(64)),
        sa.Column("actor_type", sa.String(16)),
        sa.Column("action", sa.String(64)),
        sa.Column("target", sa.String(128)),
        sa.Column("outcome", sa.String(16)),
        sa.Column("detail", sa.String(512)),
        sa.Column("request_id", sa.String(36)),
    )
    for c in ["timestamp", "actor", "action", "request_id"]:
        op.create_index(f"ix_audit_log_{c}", "audit_log", [c])

    op.create_table(
        "audit_anchors",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("entry_id_max", sa.Integer(), nullable=False),
        sa.Column("root_hex", sa.String(64), nullable=False),
        sa.Column("signature", sa.String(128), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_audit_anchors_entry_id_max", "audit_anchors",
                    ["entry_id_max"])
    op.create_index("ix_audit_anchors_created_at", "audit_anchors",
                    ["created_at"])

    op.create_table(
        "deadman_state",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("last_heartbeat", sa.DateTime(), nullable=False),
        sa.Column("armed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("shares_used", sa.Integer(), nullable=False, server_default="0"),
    )

    op.create_table(
        "decrypt_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("operator", sa.String(64)),
        sa.Column("loot_id", sa.Integer()),
        sa.Column("status", sa.String(16), server_default="pending"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("error", sa.String(255), nullable=True),
    )
    op.create_index("ix_decrypt_jobs_operator", "decrypt_jobs", ["operator"])
    op.create_index("ix_decrypt_jobs_loot_id", "decrypt_jobs", ["loot_id"])
    op.create_index("ix_decrypt_jobs_status", "decrypt_jobs", ["status"])
    op.create_index("ix_decrypt_jobs_created_at", "decrypt_jobs",
                    ["created_at"])


def downgrade():
    for t in ["decrypt_jobs", "deadman_state", "audit_anchors",
              "audit_log", "operators", "chunk_sessions", "loot",
              "command_queue", "device_dek_history", "devices"]:
        op.drop_table(t)
