"""Owner-run provisioning, identity linking and account disabling (ADR-027
#2, #4, #5, #8), and the database rules that back them."""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from auth_support import (
    TEST_AUDIENCE,
    TEST_ISSUER,
    FakeJwksEndpoint,
    InMemoryJwksClient,
    bearer,
    mint,
)
from loopcloser import admin
from loopcloser.auth import TokenVerifier
from loopcloser.persistence.models import (
    Actor,
    AuditEvent,
    Commitment,
    User,
    UserIdentity,
    WorkspaceMembership,
)
from loopcloser.services import accounts
from loopcloser.services.accounts import SYSTEM_ACTOR_ID
from loopcloser.services.commitments import workspaces_for_user

ME = "/me/workspaces"


@pytest.fixture
def verifier() -> TokenVerifier:
    return TokenVerifier(issuer=TEST_ISSUER, audience=TEST_AUDIENCE,
                         keys=InMemoryJwksClient(FakeJwksEndpoint()))


def _link(session, verifier, user_id, token, *, confirm=None, out=None):
    messages: list[str] = []
    ok = admin.run_link_identity(
        session, user_id=user_id, verifier=verifier, read_token=lambda: token,
        confirm=lambda _prompt: str(user_id) if confirm is None else confirm,
        out=(out or messages.append))
    return ok, messages


def _account_events(session, user_id):
    return session.scalars(select(AuditEvent).where(
        AuditEvent.subject_id == user_id, AuditEvent.subject_type == "user")
        .order_by(AuditEvent.occurred_at)).all()


# ------------------------------------------------------------------ provisioning

def test_provision_creates_user_actor_two_workspaces_and_owner_memberships(session):
    user = accounts.provision_user(session, email="carol@loopcloser.local", display_name="Carol",
                                   timezone_name="Asia/Karachi")
    assert accounts.human_actor(session, user.id).kind == "human"
    workspaces = workspaces_for_user(session, user.id)
    assert sorted(w.type for w in workspaces) == ["personal", "professional"]
    assert {w.timezone for w in workspaces} == {"Asia/Karachi"}
    roles = session.scalars(select(WorkspaceMembership.role).where(
        WorkspaceMembership.user_id == user.id)).all()
    assert roles == ["owner", "owner"]
    assert accounts.active_identity(session, user.id) is None       # cannot sign in until linked
    [event] = _account_events(session, user.id)
    assert (event.action, event.actor_id, event.workspace_id) == ("user_provisioned", SYSTEM_ACTOR_ID, None)
    assert event.details["performed_by"] == "owner-run command"


def test_provision_refuses_an_existing_email_instead_of_reusing_the_user(session, alice):
    with pytest.raises(accounts.AccountError, match="already exists"):
        accounts.provision_user(session, email=alice.user.email, display_name="Impostor",
                                timezone_name="UTC")
    assert session.scalar(select(text("count(*)")).select_from(User)) == 1


def test_signing_in_never_provisions_an_account(client, session):
    _r = client.get(ME, headers=bearer(mint("google-oauth2|newcomer")))
    assert _r.status_code == 403 and _r.json()["error"]["code"] == "account_not_provisioned"
    assert session.scalar(select(text("count(*)")).select_from(User)) == 0
    assert session.scalar(select(text("count(*)")).select_from(UserIdentity)) == 0


# ------------------------------------------------------------------ linking

def test_link_then_sign_in(client, session, verifier):
    user = accounts.provision_user(session, email="carol@loopcloser.local", display_name="Carol",
                                   timezone_name="UTC")
    token = mint("google-oauth2|carol")
    ok, messages = _link(session, verifier, user.id, token)
    assert ok, messages
    assert client.get(ME, headers=bearer(token)).status_code == 200
    link = accounts.active_identity(session, user.id)
    assert (link.issuer, link.subject) == (TEST_ISSUER, "google-oauth2|carol")
    event = _account_events(session, user.id)[-1]
    assert event.action == "identity_linked"
    assert event.details["subject"] == "google-oauth2|carol"
    assert token not in str(event.details) and all(token not in m for m in messages)


def test_linking_the_development_user_preserves_its_memberships_actor_and_history(client, session, verifier):
    # The dev User created by `devtools seed`, with existing work and history.
    dev = accounts.ensure_user_with_workspaces(session, email="dev-user@loopcloser.local",
                                               display_name="Dev User", timezone="UTC")
    actor_id = accounts.human_actor(session, dev.id).id
    personal = next(w for w in workspaces_for_user(session, dev.id) if w.type == "personal")
    session.close()
    token = mint("google-oauth2|owner")
    ok, _ = _link(session, verifier, dev.id, token)
    assert ok
    made = client.post(f"/workspaces/{personal.id}/commitments", headers=bearer(token),
                       json={"title": "After linking"})
    assert made.status_code == 201, made.text
    commitment = session.get(Commitment, uuid.UUID(made.json()["id"]))
    assert commitment.workspace_id == personal.id
    assert session.scalars(select(Actor.id).where(Actor.user_id == dev.id)).all() == [actor_id]
    assert len(workspaces_for_user(session, dev.id)) == 2
    event = session.scalars(select(AuditEvent).where(AuditEvent.subject_id == commitment.id)).one()
    assert event.actor_id == actor_id


def test_replaying_a_link_changes_nothing(session, verifier):
    user = accounts.provision_user(session, email="carol@loopcloser.local", display_name="Carol",
                                   timezone_name="UTC")
    token = mint("google-oauth2|carol")
    assert _link(session, verifier, user.id, token)[0]
    ok, messages = _link(session, verifier, user.id, token)
    assert not ok and "already linked" in messages[-1]
    assert session.scalar(select(text("count(*)")).select_from(UserIdentity)) == 1
    assert [e.action for e in _account_events(session, user.id)].count("identity_linked") == 1


def test_one_identity_cannot_be_linked_to_two_users(session, verifier, alice):
    other = accounts.provision_user(session, email="carol@loopcloser.local", display_name="Carol",
                                    timezone_name="UTC")
    ok, messages = _link(session, verifier, other.id, mint(alice.subject))
    assert not ok and "already linked" in messages[-1]
    assert accounts.active_identity(session, other.id) is None


def test_a_user_with_an_identity_cannot_gain_a_second(session, verifier, alice):
    ok, messages = _link(session, verifier, alice.user.id, mint("google-oauth2|second-account"))
    assert not ok and "already has" in messages[-1]


def test_an_unlinked_identity_can_never_be_linked_again(session, verifier, alice):
    accounts.unlink_identity(session, user_id=alice.user.id)
    ok, messages = _link(session, verifier, alice.user.id, mint(alice.subject))
    assert not ok and "linked before" in messages[-1]
    # A different, new identity may be linked after an unlink.
    assert _link(session, verifier, alice.user.id, mint("google-oauth2|alice-new"))[0]


@pytest.mark.parametrize("token_factory, reason", [
    (lambda: mint("google-oauth2|carol", aud="https://mcp.test.invalid"), "wrong audience"),
    (lambda: mint("google-oauth2|carol", exp=int(time.time()) - 3600), "expired"),
    (lambda: "not-a-token", "malformed"),
    (lambda: mint("google-oauth2|carol", gty="client-credentials"), "machine token"),
])
def test_link_refuses_an_invalid_token(session, verifier, token_factory, reason):
    user = accounts.provision_user(session, email="carol@loopcloser.local", display_name="Carol",
                                   timezone_name="UTC")
    ok, messages = _link(session, verifier, user.id, token_factory())
    assert not ok and reason in messages[-1]
    assert accounts.active_identity(session, user.id) is None


@pytest.mark.parametrize("iat_offset", [-timedelta(minutes=20), timedelta(minutes=5), None])
def test_link_requires_a_freshly_issued_token(session, verifier, iat_offset):
    user = accounts.provision_user(session, email="carol@loopcloser.local", display_name="Carol",
                                   timezone_name="UTC")
    now = datetime.now(timezone.utc)
    token = (mint("google-oauth2|carol", drop=("iat",)) if iat_offset is None
             else mint("google-oauth2|carol", iat=int((now + iat_offset).timestamp())))
    ok, messages = _link(session, verifier, user.id, token)
    # A future issue time is already refused by token validation itself.
    assert not ok and ("freshly issued" in messages[-1] or "not yet valid" in messages[-1])
    assert accounts.active_identity(session, user.id) is None


def test_link_needs_the_user_id_typed_again(session, verifier):
    user = accounts.provision_user(session, email="carol@loopcloser.local", display_name="Carol",
                                   timezone_name="UTC")
    ok, messages = _link(session, verifier, user.id, mint("google-oauth2|carol"), confirm="yes")
    assert not ok and messages[-1].startswith("Not confirmed")
    assert any("Personal" in m or "personal" in m for m in messages)          # User and workspaces shown
    assert accounts.active_identity(session, user.id) is None


def test_link_to_an_unknown_user_changes_nothing(session, verifier):
    ok, messages = _link(session, verifier, uuid.uuid4(), mint("google-oauth2|carol"))
    assert not ok and "No User" in messages[-1]


# ------------------------------------------------------------------ disable, enable, unlink

def test_disable_enable_and_unlink_are_audited_and_refuse_no_ops(session, alice):
    accounts.set_user_disabled(session, user_id=alice.user.id, disabled=True)
    with pytest.raises(accounts.AccountError, match="already disabled"):
        accounts.set_user_disabled(session, user_id=alice.user.id, disabled=True)
    accounts.set_user_disabled(session, user_id=alice.user.id, disabled=False)
    accounts.unlink_identity(session, user_id=alice.user.id)
    with pytest.raises(accounts.AccountError, match="no linked"):
        accounts.unlink_identity(session, user_id=alice.user.id)
    actions = [e.action for e in _account_events(session, alice.user.id)]
    assert actions == ["user_disabled", "user_enabled", "identity_unlinked"]
    # The unlinked row is kept.
    assert session.scalars(select(UserIdentity).where(UserIdentity.user_id == alice.user.id)).one().unlinked_at


# ------------------------------------------------------------------ database rules

def _raw(session, sql, **params):
    session.execute(text(sql), params)
    session.commit()


def test_issuer_subject_pair_is_unique_in_the_database(session, alice, bob):
    with pytest.raises(IntegrityError):
        session.add(UserIdentity(user_id=bob.user.id, issuer=TEST_ISSUER, subject=alice.subject))
        session.commit()
    session.rollback()


def test_at_most_one_active_identity_per_user_in_the_database(session, alice):
    with pytest.raises(IntegrityError):
        session.add(UserIdentity(user_id=alice.user.id, issuer=TEST_ISSUER, subject="google-oauth2|x"))
        session.commit()
    session.rollback()


@pytest.mark.parametrize("issuer, subject", [("", "s"), ("https://i/", "")])
def test_blank_issuer_or_subject_is_refused(session, alice, issuer, subject):
    accounts.unlink_identity(session, user_id=alice.user.id)
    with pytest.raises(IntegrityError):
        session.add(UserIdentity(user_id=alice.user.id, issuer=issuer, subject=subject))
        session.commit()
    session.rollback()


@pytest.mark.parametrize("sql", [
    "DELETE FROM user_identities WHERE user_id = :u",
    "UPDATE user_identities SET subject = 'google-oauth2|mallory' WHERE user_id = :u",
    "UPDATE user_identities SET user_id = gen_random_uuid() WHERE user_id = :u",
    "UPDATE user_identities SET issuer = 'https://evil.invalid/' WHERE user_id = :u",
])
def test_identity_rows_cannot_be_deleted_or_rewritten(session, alice, sql):
    with pytest.raises(DBAPIError, match="user_identities"):
        _raw(session, sql, u=alice.user.id)
    session.rollback()


def test_an_unlink_cannot_be_reversed_or_changed(session, alice):
    accounts.unlink_identity(session, user_id=alice.user.id)
    for sql in ("UPDATE user_identities SET unlinked_at = NULL WHERE user_id = :u",
                "UPDATE user_identities SET unlinked_at = now() + interval '1 day' WHERE user_id = :u"):
        with pytest.raises(DBAPIError, match="only allowed change is unlinking once"):
            _raw(session, sql, u=alice.user.id)
        session.rollback()


def test_unlinked_at_cannot_precede_linked_at(session, alice):
    with pytest.raises(DBAPIError):
        _raw(session, "UPDATE user_identities SET unlinked_at = linked_at - interval '1 hour' "
                      "WHERE user_id = :u", u=alice.user.id)
    session.rollback()


def test_account_audit_events_are_append_only(session, alice):
    accounts.set_user_disabled(session, user_id=alice.user.id, disabled=True)
    with pytest.raises(DBAPIError, match="append-only"):
        _raw(session, "DELETE FROM audit_events WHERE action = 'user_disabled'")
    session.rollback()


# ------------------------------------------------------------------ the command line

def test_cli_provision_disable_enable_unlink_and_show(session, alice, capsys):
    assert admin.main(["provision-user", "--email", "dana@loopcloser.local", "--display-name", "Dana",
                       "--timezone", "Europe/London"]) == 0
    dana = session.scalars(select(User).where(User.email == "dana@loopcloser.local")).one()
    assert admin.main(["disable-user", "--user-id", str(dana.id)]) == 0
    assert admin.main(["show-user", "--user-id", str(dana.id)]) == 0
    assert "DISABLED" in capsys.readouterr().out
    assert admin.main(["enable-user", "--user-id", str(dana.id)]) == 0
    assert admin.main(["unlink-identity", "--user-id", str(alice.user.id)]) == 0
    assert admin.main(["provision-user", "--email", "dana@loopcloser.local", "--display-name", "Again",
                       "--timezone", "UTC"]) == 1
    assert "already exists" in capsys.readouterr().err
    assert admin.main(["provision-user", "--email", "eve@loopcloser.local", "--display-name", "Eve",
                       "--timezone", "Mars/Olympus"]) == 1
    assert "Unknown timezone" in capsys.readouterr().err


def test_cli_link_fails_closed_without_reachable_keys_and_never_prints_the_token(session, monkeypatch,
                                                                               capsys):
    # The real command uses the configured issuer's published keys; the test
    # issuer has none, so validation fails and nothing is linked.
    user = accounts.provision_user(session, email="carol@loopcloser.local", display_name="Carol",
                                   timezone_name="UTC")
    token = mint("google-oauth2|carol")
    monkeypatch.setattr(admin.getpass, "getpass", lambda _prompt: token)
    monkeypatch.setattr("builtins.input", lambda _prompt: str(user.id))
    assert admin.main(["link-identity", "--user-id", str(user.id)]) == 1
    captured = capsys.readouterr()
    assert "signing keys unavailable" in captured.out
    assert token not in captured.out + captured.err
    assert accounts.active_identity(session, user.id) is None


# ------------------------------------------------------------------ check-token (read-only)

def _check(verifier, token):
    messages: list[str] = []
    ok = admin.run_check_token(verifier=verifier, read_token=lambda: token, out=messages.append)
    return ok, messages


def test_check_token_shows_claims_but_never_the_token(session, verifier):
    token = mint("google-oauth2|carol")
    ok, messages = _check(verifier, token)
    text_out = "\n".join(messages)
    assert ok and "ACCEPTED" in messages[-1]
    for expected in ("alg: RS256", "kid: k1", f"iss: {TEST_ISSUER}", TEST_AUDIENCE, "sub: google-oauth2|carol",
                     "exp: "):
        assert expected in text_out
    assert token not in text_out and token.split(".")[2] not in text_out
    assert session.scalar(select(text("count(*)")).select_from(UserIdentity)) == 0   # changes nothing


@pytest.mark.parametrize("token_factory, reason", [
    (lambda: mint("google-oauth2|carol", aud="spa-client-id"), "wrong audience"),         # an ID token
    (lambda: mint("google-oauth2|carol", exp=int(time.time()) - 3600), "expired"),
    (lambda: mint("abc@clients", gty="client-credentials"), "machine token"),
])
def test_check_token_reports_why_a_token_is_refused(verifier, token_factory, reason):
    ok, messages = _check(verifier, token_factory())
    assert not ok and reason in messages[-1]


def test_check_token_explains_a_non_jwt(verifier):
    ok, messages = _check(verifier, "opaque-value")
    assert not ok and "not a JWT" in messages[-1]
