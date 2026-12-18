"""Test setup. Tests run against the separate local `loopcloser_test`
database, never the development database, and wipe it between tests.

Authentication uses the TEST-ONLY token issuer in `auth_support.py`: the
client fixture replaces the app's signing-key source through a dependency
override. The application itself has no setting that loads test keys."""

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
os.environ["LOOPCLOSER_AUTH_ISSUER"] = "https://test-issuer.invalid/"
os.environ["LOOPCLOSER_AUTH_AUDIENCE"] = "https://rest-api.test.invalid"

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from auth_support import TEST_ISSUER, FakeJwksEndpoint, InMemoryJwksClient, bearer, mint  # noqa: E402
from loopcloser.api.identity import signing_keys  # noqa: E402
from loopcloser.api.main import create_app  # noqa: E402
from loopcloser.config import get_settings  # noqa: E402
from loopcloser.persistence.db import get_engine, make_session_factory  # noqa: E402
from loopcloser.persistence.models import User, UserIdentity  # noqa: E402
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
            "commitment_source_links, commitment_candidates, commitments, source_items, "
            "gmail_connections, worker_runs, workspace_memberships, workspaces, user_identities CASCADE"))
        conn.execute(text("DELETE FROM actors WHERE kind = 'human'"))
        conn.execute(text("DELETE FROM users"))


@pytest.fixture
def session() -> Iterator[Session]:
    s = make_session_factory(get_engine())()
    yield s
    s.close()


@pytest.fixture
def jwks_endpoint() -> FakeJwksEndpoint:
    return FakeJwksEndpoint()


@pytest.fixture
def jwks_client(jwks_endpoint: FakeJwksEndpoint) -> InMemoryJwksClient:
    return InMemoryJwksClient(jwks_endpoint)


@pytest.fixture
def client(jwks_client: InMemoryJwksClient) -> TestClient:
    app = create_app()
    app.dependency_overrides[signing_keys] = lambda: jwks_client
    return TestClient(app)


class Person:
    def __init__(self, session: Session, email: str, name: str, timezone: str = "UTC") -> None:
        self.user: User = ensure_user_with_workspaces(session, email=email, display_name=name,
                                                      timezone=timezone)
        ws = {w.type: w for w in workspaces_for_user(session, self.user.id)}
        self.personal = ws["personal"]
        self.professional = ws["professional"]
        # Linked directly here (test setup); real links go through the
        # owner-run command and are audited (ADR-027 #5).
        self.subject = f"google-oauth2|{name.lower()}"
        session.add(UserIdentity(user_id=self.user.id, issuer=TEST_ISSUER, subject=self.subject))
        session.commit()
        self.headers = bearer(mint(self.subject))


@pytest.fixture
def alice(session: Session) -> Person:
    return Person(session, "alice@loopcloser.local", "Alice")


@pytest.fixture
def bob(session: Session) -> Person:
    return Person(session, "bob@loopcloser.local", "Bob")


class Sources:
    """Local provenance records for one workspace (ADR-025 D1): a Gmail
    connection record, a capture Worker Run and a way to add source items."""

    def __init__(self, session: Session, workspace) -> None:
        from loopcloser.services import sources

        self._session = session
        self._sources = sources
        self.workspace = workspace
        self.connection = sources.create_gmail_connection(
            session, workspace=workspace, account_label=f"test-{workspace.id.hex[:8]}@example.test")
        self.run = sources.start_worker_run(session, workspace=workspace)
        self._n = 0

    def source(self, availability: str = "available"):
        self._n += 1
        return self._sources.record_source_item(
            self._session, connection=self.connection,
            provider_message_id=f"msg-{self._n}-{self.connection.id.hex[:6]}",
            availability=availability)

    def extract(self, title: str | None = "Send the signed contract", confidence: object = 0.95,
                source=None, **kwargs):
        """Record one extraction result as the Worker actor."""
        from loopcloser.persistence.models import Actor
        from loopcloser.services.accounts import WORKER_ACTOR_ID
        from loopcloser.services.capture import ExtractionResult, record_extraction

        source = source or self.source()
        return record_extraction(
            self._session, workspace=self.workspace, actor=self._session.get(Actor, WORKER_ACTOR_ID),
            result=ExtractionResult(source_item_id=source.id, worker_run_id=self.run.id,
                                    title=title, confidence=confidence, **kwargs))

    def detected(self, title: str = "Send the signed contract"):
        """A commitment automatically captured at `detected` (N1)."""
        return self.extract(title=title, confidence=0.95).commitment

    def candidate(self, title: str | None = "Maybe review the budget", confidence: object = 0.6, **kwargs):
        return self.extract(title=title, confidence=confidence, **kwargs).candidate


@pytest.fixture
def alice_sources(session: Session, alice: Person) -> Sources:
    return Sources(session, alice.personal)


@pytest.fixture
def bob_sources(session: Session, bob: Person) -> Sources:
    return Sources(session, bob.personal)
