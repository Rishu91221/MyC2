from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context

# Import the app's config WITHOUT triggering blueprint registration.
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Config

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

config.set_main_option("sqlalchemy.url", Config.SQLALCHEMY_DATABASE_URI)

from extensions import db
# Import all models so they register on db.metadata.
from models import (  # noqa: F401
    Device, DeviceDEKHistory, CommandQueue, Loot, ChunkSession, Operator,
    AuditLog, AuditAnchor, DeadmanState, DecryptJob, ProvisioningToken,
    WebAuthnCredential,
)
from models_ratchet import (  # noqa: F401
    DeviceRatchetState, AttestationRecord,
)

target_metadata = db.metadata


def run_migrations_offline():
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection,
                          target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
