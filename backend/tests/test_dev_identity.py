"""The development identity is strictly local and fails closed (ADR-024 #7)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from loopcloser.api.main import create_app
from loopcloser.config import Settings, UnsafeConfiguration, dev_identity_active

LOCAL_DB = "postgresql+psycopg://u:p@127.0.0.1:55432/loopcloser"


def settings(**kw) -> Settings:
    base = {"env": "development", "database_url": LOCAL_DB, "dev_identity": "enabled"}
    return Settings(_env_file=None, **{**base, **kw})


def test_default_settings_disable_the_dev_identity(monkeypatch):
    for name in ("LOOPCLOSER_ENV", "LOOPCLOSER_DEV_IDENTITY"):
        monkeypatch.delenv(name, raising=False)
    assert Settings(_env_file=None).env == "production"
    assert Settings(_env_file=None).dev_identity == "disabled"
    assert dev_identity_active(Settings(_env_file=None)) is False


def test_app_refuses_to_start_with_dev_identity_in_production():
    with pytest.raises(UnsafeConfiguration):
        create_app(settings(env="production"))


def test_app_refuses_to_start_with_dev_identity_and_a_remote_database():
    with pytest.raises(UnsafeConfiguration):
        create_app(settings(database_url="postgresql+psycopg://u:p@db.example.com:5432/loopcloser"))


def test_without_any_authentication_nobody_gets_in(alice):
    client = TestClient(create_app(settings(dev_identity="disabled")))
    r = client.get("/me/workspaces", headers=alice.headers)
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "not_authenticated"


def test_missing_or_unknown_dev_user_is_rejected(client, alice):
    assert client.get("/me/workspaces").status_code == 401
    assert client.get("/me/workspaces", headers={"X-Dev-User": "nobody@loopcloser.local"}).status_code == 401
    assert client.get("/me/workspaces", headers=alice.headers).status_code == 200
