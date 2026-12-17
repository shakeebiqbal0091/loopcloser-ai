"""Commitment Candidates and candidate review: promote (N4), not a
commitment, defer (DOMAIN_MODEL §4.4, §4.5; ADR-025)."""

from __future__ import annotations

import datetime as dt

import pytest
from sqlalchemy import func, select

from loopcloser.domain.enums import DeadlineBasis, DeadlineKind, ReviewOutcome
from loopcloser.domain.transitions import RejectionCode, TransitionRejected
from loopcloser.persistence.models import (
    Actor,
    AuditEvent,
    Commitment,
    CommitmentCandidate,
    CommitmentSourceLink,
    CommitmentVersion,
    ReviewDecision,
)
from loopcloser.services.accounts import SCHEDULER_ACTOR_ID, SYSTEM_ACTOR_ID, WORKER_ACTOR_ID
from loopcloser.services.review import decide_candidate_review


def cand_url(person, cand, suffix=""):
    return f"/workspaces/{person.personal.id}/candidates/{cand.id}{suffix}"


def decide(client, person, cand, outcome, explanation=None):
    return client.post(cand_url(person, cand, "/decisions"), headers=person.headers,
                       json={"outcome": outcome, "explanation": explanation})


def count(session, model):
    session.expire_all()
    return session.scalar(select(func.count()).select_from(model))


def test_list_and_get_candidates(client, alice, alice_sources):
    cand = alice_sources.candidate(title="Book the venue", confidence=0.8)
    r = client.get(f"/workspaces/{alice.personal.id}/candidates", headers=alice.headers)
    assert r.status_code == 200 and [c["id"] for c in r.json()] == [str(cand.id)]
    got = client.get(cand_url(alice, cand), headers=alice.headers).json()
    assert got["title"] == "Book the venue" and got["review_state"] == "awaiting_review"
    assert got["extraction_confidence"] == pytest.approx(0.8)
    assert got["source_item_id"] == str(cand.source_item_id)
    assert got["worker_run_id"] == str(alice_sources.run.id)
    assert "confidence_below_0.90" in got["uncertainty"]["routing_reasons"]
    assert got["promoted_commitment_id"] is None


def test_promote_creates_a_confirmed_commitment_with_provenance(client, session, alice, alice_sources):
    cand = alice_sources.candidate(
        title="Send the quote", confidence=0.85, deadline_kind=DeadlineKind.DATE,
        deadline_date=dt.date(2027, 1, 15), deadline_text="by 15 January",
        deadline_basis=DeadlineBasis.EXPLICIT)
    r = decide(client, alice, cand, "promote")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["candidate"]["review_state"] == "promoted"
    c = body["commitment"]
    assert c["status"] == "confirmed" and c["origin"] == "source_derived"
    assert c["deadline"]["date"] == "2027-01-15" and c["deadline"]["basis"] == "explicit"
    assert c["extraction_confidence"] == pytest.approx(0.85)
    assert body["candidate"]["promoted_commitment_id"] == c["id"]

    session.expire_all()
    v = session.scalars(select(CommitmentVersion).where(CommitmentVersion.commitment_id == c["id"])).one()
    assert (v.change_code, v.status, v.version_number) == ("N4", "confirmed", 1)
    assert str(v.review_decision_id) == body["decision_id"]
    decision = session.get(ReviewDecision, v.review_decision_id)
    assert decision.outcome == "promote" and decision.decided_by_user_id == alice.user.id
    link = session.scalars(select(CommitmentSourceLink).where(
        CommitmentSourceLink.commitment_id == c["id"])).one()
    assert link.source_item_id == cand.source_item_id and link.purpose == "provenance"
    assert session.get(Commitment, c["id"]).worker_run_id == alice_sources.run.id
    created = session.scalars(select(AuditEvent).where(AuditEvent.action == "commitment_created")).one()
    assert created.details["candidate_id"] == str(cand.id)


def test_a_candidate_is_promoted_only_once(client, session, alice, alice_sources):
    cand = alice_sources.candidate()
    assert decide(client, alice, cand, "promote").status_code == 200
    r = decide(client, alice, cand, "promote")
    assert r.status_code == 409 and r.json()["error"]["code"] == "already_promoted"
    assert count(session, Commitment) == 1


def test_not_a_commitment_requires_an_explanation(client, session, alice, alice_sources):
    cand = alice_sources.candidate()
    for explanation in (None, "   "):
        r = decide(client, alice, cand, "not_a_commitment", explanation)
        assert r.status_code == 422 and r.json()["error"]["code"] == "missing_explanation"
    assert count(session, ReviewDecision) == 0
    r = decide(client, alice, cand, "not_a_commitment", "Just an FYI email")
    assert r.status_code == 200 and r.json()["candidate"]["review_state"] == "not_a_commitment"
    assert r.json()["commitment"] is None
    # Resolved: it can no longer be promoted.
    r = decide(client, alice, cand, "promote")
    assert r.status_code == 409 and r.json()["error"]["code"] == "already_resolved"
    assert count(session, Commitment) == 0


def test_defer_keeps_the_candidate_open(client, session, alice, alice_sources):
    cand = alice_sources.candidate()
    r = decide(client, alice, cand, "defer")
    assert r.status_code == 200 and r.json()["candidate"]["review_state"] == "deferred"
    queue = client.get(f"/workspaces/{alice.personal.id}/review-items", headers=alice.headers).json()
    assert [i["candidate_id"] for i in queue] == [str(cand.id)]
    r = decide(client, alice, cand, "promote")
    assert r.status_code == 200 and r.json()["candidate"]["review_state"] == "promoted"
    decisions = list(session.scalars(select(ReviewDecision).order_by(ReviewDecision.decided_at)))
    assert decisions[1].supersedes_decision_id == decisions[0].id


def test_titleless_candidate_cannot_be_promoted(client, session, alice, alice_sources):
    cand = alice_sources.candidate(title=None)
    r = decide(client, alice, cand, "promote")
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_input"
    assert count(session, Commitment) == 0 and count(session, ReviewDecision) == 0


@pytest.mark.parametrize("outcome", ["confirm", "reject_or_cancel", "confirm_completion", "bogus"])
def test_only_candidate_outcomes_are_accepted(client, alice, alice_sources, outcome):
    cand = alice_sources.candidate()
    assert decide(client, alice, cand, outcome).status_code == 422


@pytest.mark.parametrize("actor_id", [WORKER_ACTOR_ID, SCHEDULER_ACTOR_ID, SYSTEM_ACTOR_ID])
@pytest.mark.parametrize("outcome", [ReviewOutcome.PROMOTE, ReviewOutcome.NOT_A_COMMITMENT, ReviewOutcome.DEFER])
def test_non_humans_cannot_promote_reject_or_defer(session, alice, alice_sources, actor_id, outcome):
    cand = alice_sources.candidate()
    with pytest.raises(TransitionRejected) as exc:
        decide_candidate_review(session, workspace=alice.personal, candidate_id=cand.id,
                                actor=session.get(Actor, actor_id), outcome=outcome, explanation="x")
    assert exc.value.code == RejectionCode.ACTOR_NOT_AUTHORIZED
    assert count(session, Commitment) == 0 and count(session, ReviewDecision) == 0
    assert session.get(CommitmentCandidate, cand.id).promoted_commitment_id is None
    denied = session.scalars(select(AuditEvent).where(AuditEvent.action == "denied_operation")).one()
    assert denied.actor_id == actor_id and denied.subject_id == cand.id


def test_candidates_are_isolated_between_users(client, session, alice, bob, alice_sources):
    cand = alice_sources.candidate()
    assert client.get(f"/workspaces/{bob.personal.id}/candidates", headers=bob.headers).json() == []
    assert client.get(cand_url(alice, cand), headers=bob.headers).status_code == 404
    r = client.post(f"/workspaces/{bob.personal.id}/candidates/{cand.id}/decisions", headers=bob.headers,
                    json={"outcome": "promote"})
    assert r.status_code == 404
    assert count(session, ReviewDecision) == 0


def test_candidates_are_isolated_between_a_users_workspaces(client, session, alice, alice_sources):
    cand = alice_sources.candidate()
    assert client.get(f"/workspaces/{alice.professional.id}/candidates", headers=alice.headers).json() == []
    r = client.get(f"/workspaces/{alice.professional.id}/candidates/{cand.id}", headers=alice.headers)
    assert r.status_code == 404
    r = client.post(f"/workspaces/{alice.professional.id}/candidates/{cand.id}/decisions",
                    headers=alice.headers, json={"outcome": "promote"})
    assert r.status_code == 404
    assert count(session, Commitment) == 0


def test_candidate_endpoints_require_authentication(client, alice, alice_sources):
    cand = alice_sources.candidate()
    assert client.get(f"/workspaces/{alice.personal.id}/candidates").status_code == 401
    assert client.post(cand_url(alice, cand, "/decisions"), json={"outcome": "promote"}).status_code == 401
