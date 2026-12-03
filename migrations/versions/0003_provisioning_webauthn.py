"""provisioning tokens + webauthn credentials

Revision ID: 0003_provisioning_webauthn
Revises: 0002_ratchet
Create Date: 2026-01-03 00:00:00
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_provisioning_webauthn"
down_revision = "0002_ratchet"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "provisioning_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("token", sa.String(64), unique=True, nullable=False),
        sa.Column("device_id", sa.String(64),
                  sa.ForeignKey("devices.id"), nullable=False),
        sa.Column("blob", sa.Text(), nullable=False),
        sa.Column("nonce", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("consumed_at", sa.DateTime(), nullable=True),
        sa.Column("consumed_by_ip", sa.String(64), nullable=True),
        sa.Column("created_by", sa.String(64), nullable=True),
    )
    op.create_index("ix_provisioning_tokens_token",
                    "provisioning_tokens", ["token"])
    op.create_index("ix_provisioning_tokens_device_id",
                    "provisioning_tokens", ["device_id"])
    op.create_index("ix_provisioning_tokens_expires_at",
                    "provisioning_tokens", ["expires_at"])

    op.create_table(
        "webauthn_credentials",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("operator", sa.String(64),
                  sa.ForeignKey("operators.username"), nullable=False),
        sa.Column("credential_id", sa.String(512), unique=True, nullable=False),
        sa.Column("public_key", sa.Text(), nullable=False),
        sa.Column("sign_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("aaguid", sa.String(64), nullable=True),
        sa.Column("transports", sa.String(128), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("last_used_at", sa.DateTime(), nullable=True),
        sa.Column("name", sa.String(64), nullable=True),
    )
    op.create_index("ix_webauthn_credentials_operator",
                    "webauthn_credentials", ["operator"])
    op.create_index("ix_webauthn_credentials_credential_id",
                    "webauthn_credentials", ["credential_id"])


def downgrade():
    op.drop_table("webauthn_credentials")
    op.drop_table("provisioning_tokens")
