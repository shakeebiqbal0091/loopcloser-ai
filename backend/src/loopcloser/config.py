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
    dev_identity: Literal["enabled", "disabled"] = "disabled"
    dev_timezone: str = "UTC"

    @field_validator("dev_timezone")
    @classmethod
    def _valid_timezone(cls, value: str) -> str:
        ZoneInfo(value)  # raises for an unknown IANA name
        return value


class UnsafeConfiguration(RuntimeError):
    """Raised when settings would make the development identity reachable
    outside local development (ADR-024 #7)."""


def database_is_local(url: str) -> bool:
    host = urlsplit(url.replace("postgresql+psycopg", "postgresql")).hostname
    return host in LOCAL_HOSTS


def dev_identity_active(settings: Settings) -> bool:
    """True only when the local development identity may be used.

    Fails closed: if the identity is enabled anywhere other than a local
    development or test environment with a local database, refuse to run
    instead of silently allowing or ignoring it.
    """
    if settings.dev_identity != "enabled":
        return False
    if settings.env not in ("development", "test"):
        raise UnsafeConfiguration(
            "LOOPCLOSER_DEV_IDENTITY is enabled but LOOPCLOSER_ENV is "
            f"'{settings.env}'. The development identity is local-only and must "
            "never run in production. Disable it."
        )
    if not database_is_local(settings.database_url):
        raise UnsafeConfiguration(
            "LOOPCLOSER_DEV_IDENTITY is enabled but the database is not on this "
            "computer. The development identity is local-only."
        )
    return True


@lru_cache
def get_settings() -> Settings:
    return Settings()
