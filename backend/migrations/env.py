"""Alembic migration environment. The target database is
LOOPCLOSER_DATABASE_URL, unless a caller passes an explicit URL through
config.attributes["database_url"] (used by the test suite)."""

from alembic import context
from sqlalchemy import create_engine

from loopcloser.config import get_settings
from loopcloser.persistence.models import Base

config = context.config
target_metadata = Base.metadata


def _url() -> str:
    return config.attributes.get("database_url") or get_settings().database_url


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(_url())
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
