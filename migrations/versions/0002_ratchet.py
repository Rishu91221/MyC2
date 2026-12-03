"""ratchet state + attestation records

Revision ID: 0002_ratchet
Revises: 0001_initial
Create Date: 2026-01-02 00:00:00
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_ratchet"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "device_ratchet_state",
        sa.Column("device_id", sa.String(64),
                  sa.ForeignKey("devices.id"), primary_key=True),
        sa.Column("state_ciphertext", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("updated_at", sa.DateTime(), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("last_remote_dh_pub", sa.String(64), nullable=True),
    )

    op.create_table(
        "attestation_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("device_id", sa.String(64),
                  sa.ForeignKey("devices.id"), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("valid", sa.Boolean(), nullable=False),
        sa.Column("device_integrity", sa.String(128), nullable=True),
        sa.Column("app_integrity", sa.String(64), nullable=True),
        sa.Column("account_details", sa.String(64), nullable=True),
        sa.Column("nonce", sa.String(128), nullable=True),
        sa.Column("reason", sa.String(128), nullable=True),
        sa.Column("verified_at", sa.DateTime(), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_index("ix_attestation_records_device_id",
                    "attestation_records", ["device_id"])
    op.create_index("ix_attestation_records_verified_at",
                    "attestation_records", ["verified_at"])


def downgrade():
    op.drop_table("attestation_records")
    op.drop_table("device_ratchet_state")
