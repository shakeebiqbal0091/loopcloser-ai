"""Security tests: Personal and Professional data never cross, and nobody
reaches another user's workspace."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from loopcloser.persistence.models import CommitmentVersion
from loopcloser.services.accounts import human_actor


def make(client, person, ws, title):
    r = client.post(f"/workspaces/{ws.id}/commitments", json={"title": title}, headers=person.headers)
    assert r.status_code == 201
    return r.json()


def test_personal_commitments_never_appear_in_professional(client, alice):
    p = make(client, alice, alice.personal, "Book dentist")
    w = make(client, alice, alice.professional, "Send invoice to client")
    personal = client.get(f"/workspaces/{alice.personal.id}/commitments", headers=alice.headers).json()
    professional = client.get(f"/workspaces/{alice.professional.id}/commitments", headers=alice.headers).json()
    assert [c["id"] for c in personal] == [p["id"]]
    assert [c["id"] for c in professional] == [w["id"]]


def test_commitment_cannot_be_read_or_changed_through_the_other_workspace(client, alice):
    p = make(client, alice, alice.personal, "Book dentist")
    base = f"/workspaces/{alice.professional.id}/commitments/{p['id']}"
    assert client.get(base, headers=alice.headers).status_code == 404
    assert client.get(base + "/history", headers=alice.headers).status_code == 404
    r = client.post(base + "/transitions", json={"to_status": "in_progress", "expected_status": "confirmed"},
                    headers=alice.headers)
    assert r.status_code == 404
    still = client.get(f"/workspaces/{alice.personal.id}/commitments/{p['id']}", headers=alice.headers).json()
    assert still["status"] == "confirmed"


def test_other_users_workspaces_are_invisible(client, alice, bob):
    secret = make(client, alice, alice.personal, "Alice's private task")
    for ws in (alice.personal, alice.professional):
        assert client.get(f"/workspaces/{ws.id}/commitments", headers=bob.headers).status_code == 404
        r = client.post(f"/workspaces/{ws.id}/commitments", json={"title": "x"}, headers=bob.headers)
        assert r.status_code == 404
    r = client.post(f"/workspaces/{alice.personal.id}/commitments/{secret['id']}/transitions",
                    json={"to_status": "completed", "expected_status": "confirmed"}, headers=bob.headers)
    assert r.status_code == 404
    # Not found and not authorized look the same, so existence is not revealed.
    unknown = client.get(f"/workspaces/{uuid.uuid4()}/commitments", headers=bob.headers)
    assert unknown.json() == client.get(f"/workspaces/{alice.personal.id}/commitments",
                                        headers=bob.headers).json()


def test_database_refuses_a_version_in_a_different_workspace(client, alice, session):
    """Defense in depth: even buggy code cannot attach history across workspaces."""
    p = make(client, alice, alice.personal, "Book dentist")
    session.add(CommitmentVersion(
        workspace_id=alice.professional.id, commitment_id=uuid.UUID(p["id"]), version_number=99,
        status="confirmed", previous_status=None, change_code="N3",
        actor_id=human_actor(session, alice.user.id).id, reason="x", snapshot={}))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
