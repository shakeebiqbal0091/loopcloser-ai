"""Migrations 0003 (version -> decision in the same workspace) and 0004
(human identities).

0003 keeps existing M2a and M2b records, round-trips safely, and refuses to
upgrade over a cross-workspace reference instead of deleting or rewriting it.
0004 keeps existing users and their work, round-trips safely, and refuses to
downgrade while sign-in links or disabled accounts would be lost.

These tests move the test database down (to 0002 or 0003) and back; each one
returns it to head before finishing."""

from __future__ import annotations

import pytest
from alembic import command
from sqlalchemy import text

from conftest import alembic_config
from loopcloser.persistence.db import get_engine
from loopcloser.services.accounts import human_actor

FK_SQL = ("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid = 'commitment_versions'::regclass "
          "AND contype = 'f' AND pg_get_constraintdef(oid) LIKE '%review_decisions%'")
SNAPSHOT_SQL = ("SELECT v.id, v.change_code, v.review_decision_id, d.outcome FROM commitment_versions v "
                "LEFT JOIN review_decisions d ON d.id = v.review_decision_id ORDER BY v.id")


def _fk() -> str:
    with get_engine().connect() as conn:
        return conn.execute(text(FK_SQL)).scalar_one()


def _drop_test_identities() -> None:
    """Going below 0004 refuses to discard sign-in links (see test_0004_*), so
    remove the fixtures' test links first. TRUNCATE is test-only cleanup."""
    with get_engine().begin() as conn:
        conn.execute(text("TRUNCATE user_identities"))


def _snapshot() -> list[tuple]:
    with get_engine().connect() as conn:
        return [tuple(r) for r in conn.execute(text(SNAPSHOT_SQL))]


def _make_workflow_records(client, alice, alice_sources) -> None:
    """T3, T4, N4 and a completion decision, plus a manual (M2a-style) commitment."""
    ws = alice.personal.id
    for outcome, explanation in (("confirm", None), ("reject_or_cancel", "Not mine")):
        c = alice_sources.detected()
        r = client.post(f"/workspaces/{ws}/commitments/{c.id}/review-decisions", headers=alice.headers,
                        json={"outcome": outcome, "expected_status": "detected", "explanation": explanation})
        assert r.status_code == 200, r.text
    cand = alice_sources.candidate()
    assert client.post(f"/workspaces/{ws}/candidates/{cand.id}/decisions", headers=alice.headers,
                       json={"outcome": "promote"}).status_code == 200
    manual = client.post(f"/workspaces/{ws}/commitments", headers=alice.headers, json={"title": "Manual"}).json()
    assert client.post(f"/workspaces/{ws}/commitments/{manual['id']}/transitions", headers=alice.headers,
                       json={"to_status": "completed", "expected_status": "confirmed"}).status_code == 200


def test_0003_round_trip_keeps_existing_records(client, session, alice, alice_sources):
    _make_workflow_records(client, alice, alice_sources)
    session.close()
    before = _snapshot()
    assert {row[1] for row in before} >= {"N1", "N3", "N4", "T1", "T3", "T4", "T7"}
    assert "(review_decision_id, workspace_id)" in _fk()

    cfg = alembic_config()
    _drop_test_identities()
    command.downgrade(cfg, "0002")
    try:
        assert _fk() == "FOREIGN KEY (review_decision_id) REFERENCES review_decisions(id)"
        assert _snapshot() == before
    finally:
        command.upgrade(cfg, "head")
    assert "(review_decision_id, workspace_id)" in _fk()
    assert _snapshot() == before


def test_0003_refuses_to_upgrade_over_a_cross_workspace_reference(client, session, alice, bob, alice_sources):
    _make_workflow_records(client, alice, alice_sources)
    decision_id = session.execute(text("SELECT id FROM review_decisions LIMIT 1")).scalar_one()
    bobs = client.post(f"/workspaces/{bob.personal.id}/commitments", headers=bob.headers, json={"title": "B"}).json()
    bob_actor = human_actor(session, bob.user.id).id
    session.close()

    cfg = alembic_config()
    _drop_test_identities()
    command.downgrade(cfg, "0002")
    try:
        with get_engine().begin() as conn:  # allowed by the 0001 single-column foreign key
            conn.execute(text(
                "INSERT INTO commitment_versions (id, workspace_id, commitment_id, version_number, status, "
                "previous_status, change_code, actor_id, reason, review_decision_id, snapshot, created_at) "
                "VALUES (gen_random_uuid(), :ws, :c, 99, 'confirmed', 'confirmed', 'T3', :a, 'x', :d, '{}', now())"),
                {"ws": bobs["workspace_id"], "c": bobs["id"], "a": bob_actor, "d": decision_id})
        before = _snapshot()
        try:
            command.upgrade(cfg, "head")
            raise AssertionError("upgrade should have been refused")
        except RuntimeError as exc:
            assert "another workspace" in str(exc) and str(decision_id) in str(exc)
        # Nothing was changed: still at 0002, every record intact.
        with get_engine().connect() as conn:
            assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0002"
        assert _snapshot() == before
    finally:
        # Test-only cleanup of the deliberately invalid row, then back to head.
        with get_engine().begin() as conn:
            conn.execute(text("TRUNCATE commitment_versions CASCADE"))
        command.upgrade(cfg, "head")


# ------------------------------------------------------------------ 0004 (human identities)

IDENTITY_OBJECTS_SQL = (
    "SELECT (SELECT count(*) FROM information_schema.tables WHERE table_name = 'user_identities'), "
    "(SELECT count(*) FROM information_schema.columns WHERE table_name = 'users' "
    "AND column_name = 'disabled_at'), "
    "(SELECT count(*) FROM pg_proc WHERE proname = 'loopcloser_identity_guard')")
ACCOUNT_SNAPSHOT_SQL = ("SELECT u.id, u.email, a.id, m.workspace_id, m.role FROM users u "
                        "JOIN actors a ON a.user_id = u.id "
                        "JOIN workspace_memberships m ON m.user_id = u.id ORDER BY u.id, m.workspace_id")


def _identity_objects() -> tuple:
    with get_engine().connect() as conn:
        return tuple(conn.execute(text(IDENTITY_OBJECTS_SQL)).one())


def _accounts() -> list[tuple]:
    with get_engine().connect() as conn:
        return [tuple(r) for r in conn.execute(text(ACCOUNT_SNAPSHOT_SQL))]


def test_0004_round_trip_keeps_users_and_their_work(client, session, alice, alice_sources):
    _make_workflow_records(client, alice, alice_sources)
    session.close()
    accounts_before, records_before = _accounts(), _snapshot()
    assert _identity_objects() == (1, 1, 1)

    cfg = alembic_config()
    _drop_test_identities()
    command.downgrade(cfg, "0003")
    try:
        assert _identity_objects() == (0, 0, 0)
        assert _accounts() == accounts_before and _snapshot() == records_before
    finally:
        command.upgrade(cfg, "head")
    assert _identity_objects() == (1, 1, 1)
    assert _accounts() == accounts_before and _snapshot() == records_before


def test_0004_downgrade_refuses_to_discard_linked_identities(alice):
    cfg = alembic_config()
    try:
        with pytest.raises(RuntimeError, match="Refusing to downgrade"):
            command.downgrade(cfg, "0003")
        assert _identity_objects() == (1, 1, 1)
    finally:
        command.upgrade(cfg, "head")


def test_0004_downgrade_refuses_to_discard_a_disabled_account(session, alice):
    from loopcloser.services import accounts
    accounts.set_user_disabled(session, user_id=alice.user.id, disabled=True)
    session.close()
    _drop_test_identities()
    cfg = alembic_config()
    try:
        with pytest.raises(RuntimeError, match="1 disabled accounts"):
            command.downgrade(cfg, "0003")
    finally:
        command.upgrade(cfg, "head")
