"""Test setup. Tests run against the separate local `loopcloser_test`
database, never the development database, and wipe it between tests."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from loopcloser.config import Settings

# Point the whole app at the test database BEFORE any app module reads settings.
_TEST_URL = os.environ.get("LOOPCLOSER_TEST_DATABASE_URL") or Settings().test_database_url
if not _TEST_URL or not urlsplit(_TEST_URL).path.endswith("_test"):
    raise RuntimeError("Refusing to run tests: LOOPCLOSER_TEST_DATABASE_URL must name a *_test database.")
os.environ["LOOPCLOSER_DATABASE_URL"] = _TEST_URL
os.environ["LOOPCLOSER_ENV"] = "test"
os.environ["LOOPCLOSER_DEV_IDENTITY"] = "enabled"

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from loopcloser.api.main import create_app  # noqa: E402
from loopcloser.config import get_settings  # noqa: E402
from loopcloser.persistence.db import get_engine, make_session_factory  # noqa: E402
from loopcloser.persistence.models import User  # noqa: E402
from loopcloser.services.accounts import ensure_user_with_workspaces  # noqa: E402
from loopcloser.services.commitments import workspaces_for_user  # noqa: E402

get_settings.cache_clear()
BACKEND_DIR = Path(__file__).resolve().parents[1]


def alembic_config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.attributes["database_url"] = _TEST_URL
    return cfg


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> Iterator[None]:
    """Run the real migrations down and up, so the tests also prove that the
    migration chain works from an empty database."""
    cfg = alembic_config()
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield
    get_engine().dispose()


@pytest.fixture(autouse=True)
def clean_tables() -> Iterator[None]:
    yield
    with get_engine().begin() as conn:
        # TRUNCATE is used only for test cleanup; the append-only triggers
        # still block UPDATE and DELETE of history rows.
        conn.execute(text(
            "TRUNCATE commitment_versions, review_decisions, review_items, audit_events, "
            "commitments, workspace_memberships, workspaces CASCADE"))
        conn.execute(text("DELETE FROM actors WHERE kind = 'human'"))
        conn.execute(text("DELETE FROM users"))


@pytest.fixture
def session() -> Iterator[Session]:
    s = make_session_factory(get_engine())()
    yield s
    s.close()


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


class Person:
    def __init__(self, session: Session, email: str, name: str, timezone: str = "UTC") -> None:
        self.user: User = ensure_user_with_workspaces(session, email=email, display_name=name,
                                                      timezone=timezone)
        ws = {w.type: w for w in workspaces_for_user(session, self.user.id)}
        self.personal = ws["personal"]
        self.professional = ws["professional"]
        self.headers = {"X-Dev-User": email}


@pytest.fixture
def alice(session: Session) -> Person:
    return Person(session, "alice@loopcloser.local", "Alice")


@pytest.fixture
def bob(session: Session) -> Person:
    return Person(session, "bob@loopcloser.local", "Bob")
