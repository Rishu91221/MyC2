"""extra tables for groups, notes, schedules, apks, detections

Revision ID: 0004_extra_tables
Revises: 0003_provisioning_webauthn
Create Date: 2026-01-04 00:00:00
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_extra_tables"
down_revision = "0003_provisioning_webauthn"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "device_groups",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(128), unique=True, nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "device_group_memberships",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("device_id", sa.String(64),
                  sa.ForeignKey("devices.id"), nullable=False),
        sa.Column("group_id", sa.Integer,
                  sa.ForeignKey("device_groups.id"), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("device_id", "group_id",
                            name="uq_group_membership"),
    )
    op.create_table(
        "operator_notes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("device_id", sa.String(64),
                  sa.ForeignKey("devices.id"), nullable=False),
        sa.Column("operator", sa.String(64), nullable=True),
        sa.Column("body", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "scheduled_commands",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("device_id", sa.String(64),
                  sa.ForeignKey("devices.id"), nullable=False),
        sa.Column("command", sa.Text, nullable=False),
        sa.Column("cron_expr", sa.String(128), nullable=False),
        sa.Column("next_run_at", sa.DateTime, nullable=True),
        sa.Column("last_run_at", sa.DateTime, nullable=True),
        sa.Column("enabled", sa.Boolean, nullable=False,
                  server_default=sa.true()),
        sa.Column("created_by", sa.String(64), nullable=True),
    )
    op.create_table(
        "built_apks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("device_id", sa.String(64),
                  sa.ForeignKey("devices.id"), nullable=True),
        sa.Column("filename", sa.String(256), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("config_json", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("created_by", sa.String(64), nullable=True),
        sa.Column("download_count", sa.Integer, nullable=False,
                  server_default="0"),
    )
    op.create_table(
        "detections",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("device_id", sa.String(64),
                  sa.ForeignKey("devices.id"), nullable=False),
        sa.Column("kind", sa.String(64), nullable=False),
        sa.Column("detail", sa.Text, nullable=True),
        sa.Column("severity", sa.String(32), nullable=False,
                  server_default="info"),
        sa.Column("detected_at", sa.DateTime, nullable=False),
    )


def downgrade():
    op.drop_table("detections")
    op.drop_table("built_apks")
    op.drop_table("scheduled_commands")
    op.drop_table("operator_notes")
    op.drop_table("device_group_memberships")
    op.drop_table("device_groups")
