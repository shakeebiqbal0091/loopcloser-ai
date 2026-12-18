"""Application settings, read from environment variables (or backend/.env).
No secrets live in source code (CLAUDE.md §13)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="LOOPCLOSER_", env_file=BACKEND_DIR / ".env", extra="ignore"
    )

    env: Literal["development", "test", "production"] = "production"
    database_url: str = ""
    test_database_url: str = ""
    # Auth0 (ADR-026, ADR-027). Not secrets: the tenant's token issuer, exactly
    # as it appears in tokens (Auth0 adds a trailing slash), and the REST API's
    # audience (its API identifier in Auth0).
    auth_issuer: str = ""
    auth_audience: str = ""
    # Optional, not a secret: the Client ID of the Auth0 single-page application
    # used only to sign in from the local API docs page (/docs) with PKCE. When
    # empty, the docs page offers no sign-in.
    auth_docs_client_id: str = ""
    dev_timezone: str = "UTC"

    @field_validator("dev_timezone")
    @classmethod
    def _valid_timezone(cls, value: str) -> str:
        ZoneInfo(value)  # raises for an unknown IANA name
        return value


class UnsafeConfiguration(RuntimeError):
    """Raised when settings are missing or unsafe; the app refuses to start
    rather than run without verifiable authentication (fail closed)."""


def database_is_local(url: str) -> bool:
    host = urlsplit(url.replace("postgresql+psycopg", "postgresql")).hostname
    return host in LOCAL_HOSTS


def jwks_url(settings: Settings) -> str:
    """The issuer's signing keys, checked for a safe configuration first.

    Fails closed (ADR-027 #6): without an HTTPS issuer and an audience the
    application refuses to start. There is no setting that disables
    authentication or loads other keys.
    """
    parts = urlsplit(settings.auth_issuer)
    if parts.scheme != "https" or not parts.hostname or parts.query or parts.fragment:
        raise UnsafeConfiguration(
            "LOOPCLOSER_AUTH_ISSUER must be the Auth0 tenant's HTTPS issuer, for example "
            "https://<tenant>.<region>.auth0.com/ (see docs/project/README.md).")
    if not settings.auth_audience.strip():
        raise UnsafeConfiguration(
            "LOOPCLOSER_AUTH_AUDIENCE must be the REST API identifier configured in Auth0.")
    return settings.auth_issuer.rstrip("/") + "/.well-known/jwks.json"


def require_local_development(settings: Settings, purpose: str) -> None:
    """Development-only helpers (fake data, seeding) run only in a local
    development or test environment against a database on this computer."""
    if settings.env not in ("development", "test") or not database_is_local(settings.database_url):
        raise UnsafeConfiguration(
            f"Refusing to {purpose}: this helper runs only with LOOPCLOSER_ENV=development "
            "or test and a database on this computer.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
