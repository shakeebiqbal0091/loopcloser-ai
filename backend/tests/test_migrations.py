"""Migration 0003 (version -> decision in the same workspace): it keeps
existing M2a and M2b records, round-trips safely, and refuses to upgrade
over a cross-workspace reference instead of deleting or rewriting it.

These tests move the test database down to 0002 and back; each one returns
it to head before finishing."""

from __future__ import annotations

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
