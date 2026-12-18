"""Human authentication for the REST API (ADR-026, ADR-027). Replaces the
former development-identity tests: there is no development login any more
(ADR-024 #7), and every request needs a valid Auth0 access token whose
identity is linked to an enabled, provisioned User."""

from __future__ import annotations

import logging
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from auth_support import (
    MCP_AUDIENCE,
    OTHER_KEY,
    TEST_ISSUER,
    bearer,
    mint,
    unsigned_token,
)
from loopcloser.api.main import create_app
from loopcloser.config import Settings, UnsafeConfiguration
from loopcloser.persistence.models import AuditEvent, UserIdentity, WorkspaceMembership
from loopcloser.services import accounts

ME = "/me/workspaces"


def _settings(**kw) -> Settings:
    base = {"env": "development", "database_url": "postgresql+psycopg://u:p@127.0.0.1:55432/x",
            "auth_issuer": "https://tenant.example.auth0.com/", "auth_audience": "https://api.example"}
    return Settings(_env_file=None, **{**base, **kw})


def _rejected(r, code: str = "not_authenticated") -> None:
    assert r.status_code == (401 if code == "not_authenticated" else 403), r.text
    assert r.json()["error"]["code"] == code


# ------------------------------------------------------------------ configuration

def test_app_refuses_to_start_without_auth_configuration(monkeypatch):
    for name in ("LOOPCLOSER_AUTH_ISSUER", "LOOPCLOSER_AUTH_AUDIENCE"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(UnsafeConfiguration):
        create_app(Settings(_env_file=None))


@pytest.mark.parametrize("issuer", ["", "http://tenant.example.auth0.com/", "tenant.example.auth0.com",
                                    "https:///", "https://tenant.example.auth0.com/?x=1"])
def test_app_refuses_to_start_without_an_https_issuer(issuer):
    with pytest.raises(UnsafeConfiguration):
        create_app(_settings(auth_issuer=issuer))


def test_app_refuses_to_start_without_an_audience():
    with pytest.raises(UnsafeConfiguration):
        create_app(_settings(auth_audience="  "))


def test_no_setting_can_enable_a_development_login_or_load_other_keys():
    # The complete list of settings: nothing turns authentication off, enables
    # X-Dev-User or points at test keys (ADR-024 #7, ADR-027 #6).
    assert set(Settings.model_fields) == {"env", "database_url", "test_database_url", "auth_issuer",
                                          "auth_audience", "auth_docs_client_id", "dev_timezone"}


# ------------------------------------------------------------------ docs-page sign-in

def test_docs_page_offers_no_sign_in_without_a_client_id():
    app = create_app(_settings())
    assert "Auth0" not in app.openapi().get("components", {}).get("securitySchemes", {})
    assert app.swagger_ui_init_oauth is None


def test_docs_page_sign_in_uses_pkce_google_and_this_api_audience_without_secrets():
    app = create_app(_settings(auth_docs_client_id="spa-client-id"))
    scheme = app.openapi()["components"]["securitySchemes"]["Auth0"]
    flow = scheme["flows"]["authorizationCode"]
    assert flow["authorizationUrl"] == "https://tenant.example.auth0.com/authorize"
    assert flow["tokenUrl"] == "https://tenant.example.auth0.com/oauth/token"
    assert list(flow["scopes"]) == ["openid"]                       # no offline_access: no refresh token
    oauth = app.swagger_ui_init_oauth
    assert oauth["usePkceWithAuthorizationCodeGrant"] is True
    assert oauth["additionalQueryStringParams"] == {"audience": "https://api.example",
                                                    "connection": "google-oauth2"}
    assert "clientSecret" not in oauth
    protected = app.openapi()["paths"]["/me/workspaces"]["get"]["security"]
    assert {"Auth0": ["openid"]} in protected and {"HTTPBearer": []} in protected
    assert "security" not in app.openapi()["paths"]["/health"]["get"]
    client = TestClient(app)
    assert client.get("/docs/oauth2-redirect").status_code == 200


def test_docs_sign_in_grants_nothing_by_itself(alice):
    # Same validation applies whichever way the token was obtained.
    app = create_app(_settings(auth_docs_client_id="spa-client-id"))
    _rejected(TestClient(app).get(ME))


def test_production_style_app_fails_closed_when_keys_cannot_be_fetched(alice):
    # A real app pointed at an issuer that does not exist: no override, so the
    # key fetch fails and the request is refused, never let through.
    client = TestClient(create_app(_settings(auth_issuer="https://issuer.invalid/",
                                             auth_audience="https://rest-api.test.invalid")))
    _rejected(client.get(ME, headers=alice.headers))


# ------------------------------------------------------------------ valid tokens

def test_valid_token_reaches_only_the_users_own_workspaces(client, alice, bob):
    r = client.get(ME, headers=alice.headers)
    assert r.status_code == 200
    assert {w["id"] for w in r.json()} == {str(alice.personal.id), str(alice.professional.id)}


def test_token_within_clock_skew_leeway_is_accepted(client, alice):
    now = int(time.time())
    assert client.get(ME, headers=bearer(mint(alice.subject, exp=now - 30))).status_code == 200


def test_single_string_audience_is_accepted(client, alice):
    from auth_support import TEST_AUDIENCE
    assert client.get(ME, headers=bearer(mint(alice.subject, aud=TEST_AUDIENCE))).status_code == 200


# ------------------------------------------------------------------ rejected tokens

def test_missing_token_is_401_with_bearer_challenge(client, alice):
    r = client.get(ME)
    _rejected(r)
    assert r.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("headers", [
    {"X-Dev-User": "alice@loopcloser.local"},          # the removed development identity
    {"Authorization": "Basic YWxpY2U6c2VjcmV0"},
    {"Authorization": "Bearer"},
    {"Authorization": "Bearer not-a-jwt"},
    {"Authorization": "Bearer a.b.c"},
])
def test_missing_or_malformed_credentials_are_401(client, alice, headers):
    _rejected(client.get(ME, headers=headers))


@pytest.mark.parametrize("token_kwargs", [
    pytest.param({"key": OTHER_KEY}, id="bad-signature"),
    pytest.param({"iss": "https://evil.invalid/"}, id="wrong-issuer"),
    pytest.param({"iss": "https://test-issuer.invalid/extra"}, id="issuer-prefix-only"),
    pytest.param({"aud": MCP_AUDIENCE}, id="mcp-audience"),
    pytest.param({"aud": [MCP_AUDIENCE, TEST_ISSUER + "userinfo"]}, id="other-audiences"),
    pytest.param({"exp": int(time.time()) - 3600}, id="expired"),
    pytest.param({"nbf": int(time.time()) + 600}, id="not-yet-valid"),
    pytest.param({"drop": ("exp",)}, id="no-expiry"),
    pytest.param({"drop": ("aud",)}, id="no-audience"),
    pytest.param({"drop": ("iss",)}, id="no-issuer"),
    pytest.param({"drop": ("sub",)}, id="no-subject"),
    pytest.param({"sub": "  "}, id="blank-subject"),
    pytest.param({"kid": None}, id="no-key-id"),
    pytest.param({"algorithm": "RS512"}, id="rs512"),
    pytest.param({"algorithm": "PS256"}, id="ps256"),
])
def test_invalid_tokens_are_401(client, alice, token_kwargs):
    kwargs = {"sub": alice.subject, **token_kwargs}
    subject = kwargs.pop("sub")
    _rejected(client.get(ME, headers=bearer(mint(subject, **kwargs))))


def test_hmac_and_unsigned_tokens_are_401(client, alice):
    hs = mint(alice.subject, algorithm="HS256", key="a-shared-secret-that-is-long-enough-32b")
    _rejected(client.get(ME, headers=bearer(hs)))
    _rejected(client.get(ME, headers=bearer(unsigned_token(sub=alice.subject))))


def test_machine_tokens_are_refused_as_humans(client, alice, session):
    # Even when a machine subject has (wrongly) been linked to a User, its
    # tokens never act as that human (ADR-027 #7).
    machine = accounts.provision_user(session, email="m2m@loopcloser.local", display_name="M2M",
                                      timezone_name="UTC")
    session.add(UserIdentity(user_id=machine.id, issuer=TEST_ISSUER, subject="abc123@clients"))
    session.commit()
    _rejected(client.get(ME, headers=bearer(mint("abc123@clients"))))
    _rejected(client.get(ME, headers=bearer(mint(alice.subject, gty="client-credentials"))))


# ------------------------------------------------------------------ signing keys

def test_unknown_key_id_refetches_at_most_once_per_cooldown(client, alice, jwks_endpoint, jwks_client):
    assert client.get(ME, headers=alice.headers).status_code == 200
    assert jwks_endpoint.fetches == 1
    forged = bearer(mint(alice.subject, kid="k9", key=OTHER_KEY))
    for _ in range(5):                       # repeated unknown keys inside the cooldown
        _rejected(client.get(ME, headers=forged))
    assert jwks_endpoint.fetches == 1        # no extra fetches
    jwks_client.let_cooldown_pass()
    _rejected(client.get(ME, headers=forged))
    assert jwks_endpoint.fetches == 2        # exactly one bounded refresh


def test_key_rotation_new_key_accepted_after_refresh_old_key_still_valid(client, alice, jwks_endpoint,
                                                                        jwks_client):
    assert client.get(ME, headers=alice.headers).status_code == 200
    jwks_endpoint.published = ["k1", "k2"]   # Auth0 publishes the next key alongside the current one
    jwks_client.let_cooldown_pass()
    assert client.get(ME, headers=bearer(mint(alice.subject, kid="k2"))).status_code == 200
    assert client.get(ME, headers=alice.headers).status_code == 200
    # Old key withdrawn by the issuer. Known limitation: a key already cached
    # stays trusted until the cached list expires (at most 10 minutes),
    # because only an unknown key id triggers a re-fetch.
    jwks_endpoint.published = ["k2"]
    assert client.get(ME, headers=alice.headers).status_code == 200
    jwks_client.let_cache_expire()
    _rejected(client.get(ME, headers=alice.headers))
    assert client.get(ME, headers=bearer(mint(alice.subject, kid="k2"))).status_code == 200


def test_jwks_outage_fails_closed_then_recovers(client, alice, jwks_endpoint):
    jwks_endpoint.fail = True
    _rejected(client.get(ME, headers=alice.headers))
    jwks_endpoint.fail = False
    assert client.get(ME, headers=alice.headers).status_code == 200


def test_tokens_are_never_logged(client, alice, caplog):
    token = mint(alice.subject, aud=MCP_AUDIENCE)
    with caplog.at_level(logging.INFO, logger="loopcloser.auth"):
        _rejected(client.get(ME, headers=bearer(token)))
    assert "wrong audience" in caplog.text
    assert token not in caplog.text and token.split(".")[1] not in caplog.text


# ------------------------------------------------------------------ LoopCloser authorization

def test_unlinked_identity_is_403_and_creates_nothing(client, alice, session):
    users_before = session.scalars(select(accounts.User)).all()
    _rejected(client.get(ME, headers=bearer(mint("google-oauth2|stranger"))), "account_not_provisioned")
    session.expire_all()
    assert len(session.scalars(select(accounts.User)).all()) == len(users_before)


def test_email_claim_never_links_an_account(client, alice):
    # Same email as Alice, different subject: not Alice.
    token = mint("google-oauth2|someone-else", email=alice.user.email, email_verified=True)
    _rejected(client.get(ME, headers=bearer(token)), "account_not_provisioned")


def test_identity_is_the_exact_issuer_and_subject_pair(client, alice, session):
    link = session.scalar(select(UserIdentity).where(UserIdentity.user_id == alice.user.id))
    assert (link.issuer, link.subject) == (TEST_ISSUER, alice.subject)
    # A near-miss subject is a different identity.
    _rejected(client.get(ME, headers=bearer(mint(alice.subject.upper()))), "account_not_provisioned")
    _rejected(client.get(ME, headers=bearer(mint(alice.subject + " "))), "account_not_provisioned")


def test_disabled_account_is_refused_immediately_and_can_be_re_enabled(client, alice, session):
    assert client.get(ME, headers=alice.headers).status_code == 200
    accounts.set_user_disabled(session, user_id=alice.user.id, disabled=True)
    _rejected(client.get(ME, headers=alice.headers), "account_disabled")          # same, unexpired token
    _rejected(client.get(f"/workspaces/{alice.personal.id}/commitments", headers=alice.headers),
              "account_disabled")
    accounts.set_user_disabled(session, user_id=alice.user.id, disabled=False)
    assert client.get(ME, headers=alice.headers).status_code == 200
    # Disabling kept the Actor and memberships.
    assert accounts.human_actor(session, alice.user.id)
    assert len(session.scalars(select(WorkspaceMembership).where(
        WorkspaceMembership.user_id == alice.user.id)).all()) == 2


def test_unlinked_identity_is_refused_immediately(client, alice, session):
    accounts.unlink_identity(session, user_id=alice.user.id)
    _rejected(client.get(ME, headers=alice.headers), "account_not_provisioned")


def test_membership_removal_takes_effect_on_the_next_request(client, alice, session):
    url = f"/workspaces/{alice.professional.id}/commitments"
    assert client.get(url, headers=alice.headers).status_code == 200
    session.execute(delete(WorkspaceMembership).where(
        WorkspaceMembership.workspace_id == alice.professional.id))
    session.commit()
    assert client.get(url, headers=alice.headers).status_code == 404      # same, unexpired token
    assert client.get(f"/workspaces/{alice.personal.id}/commitments", headers=alice.headers).status_code == 200


def test_a_valid_token_never_reaches_another_users_workspace(client, alice, bob):
    for ws in (bob.personal, bob.professional):
        assert client.get(f"/workspaces/{ws.id}/commitments", headers=alice.headers).status_code == 404
        assert client.post(f"/workspaces/{ws.id}/commitments", headers=alice.headers,
                           json={"title": "intrusion"}).status_code == 404


def test_personal_and_professional_stay_separate_with_real_tokens(client, alice):
    made = client.post(f"/workspaces/{alice.personal.id}/commitments", headers=alice.headers,
                       json={"title": "Personal only"}).json()
    assert client.get(f"/workspaces/{alice.professional.id}/commitments/{made['id']}",
                      headers=alice.headers).status_code == 404
    assert client.get(f"/workspaces/{alice.professional.id}/commitments", headers=alice.headers).json() == []


def test_actions_are_recorded_against_the_users_human_actor(client, alice, session):
    made = client.post(f"/workspaces/{alice.personal.id}/commitments", headers=alice.headers,
                       json={"title": "Who did this?"}).json()
    event = session.scalars(select(AuditEvent).where(AuditEvent.subject_id == made["id"])).one()
    assert event.actor_id == accounts.human_actor(session, alice.user.id).id
