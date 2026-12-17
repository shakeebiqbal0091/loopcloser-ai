"""Commitment review (T3, T4, defer), D2 review opening, the T2-b and C1
same-action paths, and the review queue (ADR-025; STATE_TRANSITIONS §7, §10)."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select

from loopcloser.domain.enums import CommitmentStatus as S
from loopcloser.domain.enums import ReviewOutcome
from loopcloser.domain.transitions import RejectionCode, TransitionRejected
from loopcloser.persistence.models import (
    Actor,
    AuditEvent,
    CommitmentVersion,
    ReviewDecision,
    ReviewItem,
)
from loopcloser.services.accounts import SCHEDULER_ACTOR_ID, SYSTEM_ACTOR_ID, WORKER_ACTOR_ID
from loopcloser.services.commitments import apply_transition
from loopcloser.services.review import decide_commitment_review


def url(person, c, suffix=""):
    return f"/workspaces/{person.personal.id}/commitments/{c.id}{suffix}"


def decide(client, person, c, outcome, expected, explanation=None):
    return client.post(url(person, c, "/review-decisions"), headers=person.headers,
                       json={"outcome": outcome, "expected_status": expected, "explanation": explanation})


def transition(client, person, c, to, expected, reason=None):
    return client.post(url(person, c, "/transitions"), headers=person.headers,
                       json={"to_status": to, "expected_status": expected, "reason": reason})


def versions(session, c):
    session.expire_all()
    return list(session.scalars(select(CommitmentVersion).where(CommitmentVersion.commitment_id == c.id)
                                .order_by(CommitmentVersion.version_number)))


def review_items(session, c):
    session.expire_all()
    return list(session.scalars(select(ReviewItem).where(ReviewItem.commitment_id == c.id,
                                                         ReviewItem.review_type == "commitment_review")
                                .order_by(ReviewItem.created_at)))


def status_events(session, c):
    return list(session.scalars(select(AuditEvent).where(
        AuditEvent.subject_id == c.id, AuditEvent.action == "commitment_status_changed")
        .order_by(AuditEvent.occurred_at)))


@pytest.fixture
def needs_review(client, alice, alice_sources):
    c = alice_sources.detected()
    assert transition(client, alice, c, "needs_review", "detected").status_code == 200
    return c


# --- D2: opening reviews ---------------------------------------------------

def test_human_t1_opens_exactly_one_commitment_review(session, needs_review):
    items = review_items(session, needs_review)
    assert len(items) == 1 and items[0].is_open


def test_worker_t1_opens_a_commitment_review(session, alice, alice_sources):
    c = alice_sources.detected()
    apply_transition(session, workspace=alice.personal, commitment_id=c.id,
                     actor=session.get(Actor, WORKER_ACTOR_ID), to_status=S.NEEDS_REVIEW,
                     expected_status=S.DETECTED, reason=None)
    items = review_items(session, c)
    assert len(items) == 1 and items[0].is_open and items[0].created_by_actor_id == WORKER_ACTOR_ID


def test_t16_into_needs_review_opens_a_new_review(client, session, alice, needs_review):
    assert decide(client, alice, needs_review, "reject_or_cancel", "needs_review").status_code == 200
    r = transition(client, alice, needs_review, "needs_review", "cancelled", reason="It was real after all")
    assert r.status_code == 200, r.text
    items = review_items(session, needs_review)
    assert [i.is_open for i in items] == [False, True]


def test_reopening_a_previously_confirmed_commitment_opens_no_review(client, session, alice, needs_review):
    assert decide(client, alice, needs_review, "confirm", "needs_review").status_code == 200
    assert transition(client, alice, needs_review, "cancelled", "confirmed").status_code == 200
    r = transition(client, alice, needs_review, "confirmed", "cancelled", reason="Back on")
    assert r.status_code == 200 and r.json()["status"] == "confirmed"
    assert [i.is_open for i in review_items(session, needs_review)] == [False]


def test_manual_commitments_get_no_review(client, session, alice):
    r = client.post(f"/workspaces/{alice.personal.id}/commitments", headers=alice.headers,
                    json={"title": "Water the plants"})
    assert r.status_code == 201
    assert session.scalar(select(func.count()).select_from(ReviewItem)) == 0


# --- deciding a needs_review commitment ------------------------------------

def test_confirm_applies_t3_and_the_version_references_the_decision(client, session, alice, needs_review):
    r = decide(client, alice, needs_review, "confirm", "needs_review")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["commitment"]["status"] == "confirmed"
    assert body["review_item"]["open"] is False and body["review_item"]["current_outcome"] == "confirm"
    v = versions(session, needs_review)[-1]
    assert (v.change_code, v.previous_status, v.status) == ("T3", "needs_review", "confirmed")
    assert str(v.review_decision_id) == body["decision_id"]
    decision = session.get(ReviewDecision, v.review_decision_id)
    assert decision.decided_by_user_id == alice.user.id and decision.outcome == "confirm"


def test_reject_applies_t4(client, session, alice, needs_review):
    r = decide(client, alice, needs_review, "reject_or_cancel", "needs_review", "Not mine")
    assert r.status_code == 200 and r.json()["commitment"]["status"] == "cancelled"
    v = versions(session, needs_review)[-1]
    assert v.change_code == "T4" and v.review_decision_id is not None
    assert session.get(ReviewDecision, v.review_decision_id).explanation == "Not mine"


def test_defer_keeps_review_open_and_status_unchanged(client, session, alice, needs_review):
    r = decide(client, alice, needs_review, "defer", "needs_review")
    assert r.status_code == 200
    assert r.json()["commitment"]["status"] == "needs_review"
    assert r.json()["review_item"]["open"] is True
    assert len(versions(session, needs_review)) == 2  # N1, T1: defer changes no status
    # A later decision supersedes the deferral.
    assert decide(client, alice, needs_review, "confirm", "needs_review").status_code == 200
    decisions = list(session.scalars(select(ReviewDecision).order_by(ReviewDecision.decided_at)))
    assert [d.outcome for d in decisions] == ["defer", "confirm"]
    assert decisions[1].supersedes_decision_id == decisions[0].id


def test_resolved_review_cannot_be_decided_again(client, alice, needs_review):
    assert decide(client, alice, needs_review, "confirm", "needs_review").status_code == 200
    r = decide(client, alice, needs_review, "reject_or_cancel", "confirmed")
    assert r.status_code == 422  # 'confirmed' is not a reviewable expected status
    r = decide(client, alice, needs_review, "reject_or_cancel", "needs_review")
    assert r.status_code == 409 and r.json()["error"]["code"] == "stale_status"


@pytest.mark.parametrize("target", ["confirmed", "cancelled"])
def test_t3_and_t4_stay_rejected_through_the_transitions_endpoint(client, session, alice, needs_review, target):
    r = transition(client, alice, needs_review, target, "needs_review", reason="trying")
    assert r.status_code == 409 and r.json()["error"]["code"] == "missing_decision"
    assert "review-decisions" in r.json()["error"]["message"]
    assert len(versions(session, needs_review)) == 2


def test_stale_expected_status_is_rejected(client, session, alice, needs_review):
    r = decide(client, alice, needs_review, "confirm", "detected")
    assert r.status_code == 409 and r.json()["error"]["code"] == "stale_status"
    assert len(versions(session, needs_review)) == 2


def test_invalid_outcome_is_rejected(client, alice, needs_review):
    r = decide(client, alice, needs_review, "promote", "needs_review")
    assert r.status_code == 422


# --- same-action paths -----------------------------------------------------

def test_t2b_confirms_a_detected_commitment_in_two_recorded_steps(client, session, alice, alice_sources):
    c = alice_sources.detected()
    r = decide(client, alice, c, "confirm", "detected")
    assert r.status_code == 200, r.text
    assert r.json()["commitment"]["status"] == "confirmed"
    vs = versions(session, c)
    assert [(v.change_code, v.status) for v in vs] == [("N1", "detected"), ("T1", "needs_review"),
                                                       ("T3", "confirmed")]
    assert vs[1].review_decision_id is None and str(vs[2].review_decision_id) == r.json()["decision_id"]
    assert vs[1].actor_id == vs[2].actor_id  # both steps by the user
    assert [e.details["transition"] for e in status_events(session, c)] == ["T1", "T3"]
    items = review_items(session, c)
    assert len(items) == 1 and not items[0].is_open


def test_c1_rejects_a_detected_commitment_with_explanation(client, session, alice, alice_sources):
    c = alice_sources.detected()
    r = decide(client, alice, c, "reject_or_cancel", "detected", "False positive: a newsletter")
    assert r.status_code == 200, r.text
    assert r.json()["commitment"]["status"] == "cancelled"
    vs = versions(session, c)
    assert [v.change_code for v in vs] == ["N1", "T1", "T4"]
    decision = session.get(ReviewDecision, vs[2].review_decision_id)
    assert decision.explanation == "False positive: a newsletter"
    assert [e.details["transition"] for e in status_events(session, c)] == ["T1", "T4"]


@pytest.mark.parametrize("explanation", [None, "", "   "])
def test_c1_requires_an_explanation_and_changes_nothing_without_one(client, session, alice, alice_sources,
                                                                    explanation):
    c = alice_sources.detected()
    r = decide(client, alice, c, "reject_or_cancel", "detected", explanation)
    assert r.status_code == 422 and r.json()["error"]["code"] == "missing_explanation"
    assert [v.change_code for v in versions(session, c)] == ["N1"]
    assert review_items(session, c) == []


def test_defer_is_not_available_for_a_detected_commitment(client, session, alice, alice_sources):
    c = alice_sources.detected()
    r = decide(client, alice, c, "defer", "detected")
    assert r.status_code == 409
    assert [v.change_code for v in versions(session, c)] == ["N1"]


def test_direct_t2_and_detected_to_cancelled_stay_rejected(client, session, alice, alice_sources):
    c = alice_sources.detected()
    assert transition(client, alice, c, "confirmed", "detected").json()["error"]["code"] == "not_permitted"
    assert transition(client, alice, c, "cancelled", "detected").json()["error"]["code"] == "not_permitted"
    assert [v.change_code for v in versions(session, c)] == ["N1"]


def test_commitments_outside_review_cannot_be_review_decided(client, alice):
    r = client.post(f"/workspaces/{alice.personal.id}/commitments", headers=alice.headers,
                    json={"title": "Water the plants"})
    c = type("C", (), {"id": r.json()["id"]})
    r = decide(client, alice, c, "confirm", "needs_review")
    assert r.status_code == 409


# --- authority -------------------------------------------------------------

@pytest.mark.parametrize("actor_id", [WORKER_ACTOR_ID, SCHEDULER_ACTOR_ID, SYSTEM_ACTOR_ID])
@pytest.mark.parametrize("outcome", [ReviewOutcome.CONFIRM, ReviewOutcome.REJECT_OR_CANCEL, ReviewOutcome.DEFER])
def test_non_humans_cannot_decide_commitment_reviews(session, alice, needs_review, actor_id, outcome):
    with pytest.raises(TransitionRejected) as exc:
        decide_commitment_review(session, workspace=alice.personal, commitment_id=needs_review.id,
                                 actor=session.get(Actor, actor_id), outcome=outcome,
                                 expected_status=S.NEEDS_REVIEW, explanation="x")
    assert exc.value.code == RejectionCode.ACTOR_NOT_AUTHORIZED
    assert len(versions(session, needs_review)) == 2
    assert session.scalar(select(func.count()).select_from(ReviewDecision)) == 0
    denied = session.scalars(select(AuditEvent).where(AuditEvent.action == "denied_operation")).one()
    assert denied.actor_id == actor_id


def test_worker_cannot_t2b_a_detected_commitment(session, alice, alice_sources):
    c = alice_sources.detected()
    with pytest.raises(TransitionRejected):
        decide_commitment_review(session, workspace=alice.personal, commitment_id=c.id,
                                 actor=session.get(Actor, WORKER_ACTOR_ID), outcome=ReviewOutcome.CONFIRM,
                                 expected_status=S.DETECTED, explanation=None)
    assert [v.change_code for v in versions(session, c)] == ["N1"]


# --- review queue and isolation ---------------------------------------------

def test_queue_lists_open_and_deferred_items_but_not_resolved_ones(client, alice, alice_sources):
    a, b, d = alice_sources.detected("A"), alice_sources.detected("B"), alice_sources.detected("D")
    for c in (a, b, d):
        transition(client, alice, c, "needs_review", "detected")
    cand = alice_sources.candidate()
    decide(client, alice, a, "confirm", "needs_review")
    decide(client, alice, b, "defer", "needs_review")

    q = client.get(f"/workspaces/{alice.personal.id}/review-items?open=true", headers=alice.headers).json()
    assert {(i["commitment_id"] or i["candidate_id"]) for i in q} == {str(b.id), str(d.id), str(cand.id)}
    deferred = next(i for i in q if i["commitment_id"] == str(b.id))
    assert deferred["open"] and deferred["current_outcome"] == "defer"
    everything = client.get(f"/workspaces/{alice.personal.id}/review-items?open=false", headers=alice.headers)
    assert len(everything.json()) == 4


def test_queue_is_workspace_scoped(client, alice, bob, alice_sources, needs_review):
    assert client.get(f"/workspaces/{alice.professional.id}/review-items", headers=alice.headers).json() == []
    r = client.get(f"/workspaces/{alice.personal.id}/review-items", headers=bob.headers)
    assert r.status_code == 404


def test_other_users_cannot_decide_reviews(client, session, alice, bob, needs_review):
    r = client.post(f"/workspaces/{bob.personal.id}/commitments/{needs_review.id}/review-decisions",
                    headers=bob.headers, json={"outcome": "confirm", "expected_status": "needs_review"})
    assert r.status_code == 404
    r = client.post(url(alice, needs_review, "/review-decisions"), headers=bob.headers,
                    json={"outcome": "confirm", "expected_status": "needs_review"})
    assert r.status_code == 404
    assert len(versions(session, needs_review)) == 2


def test_review_decision_through_the_wrong_workspace_is_not_found(client, alice, needs_review):
    r = client.post(f"/workspaces/{alice.professional.id}/commitments/{needs_review.id}/review-decisions",
                    headers=alice.headers, json={"outcome": "confirm", "expected_status": "needs_review"})
    assert r.status_code == 404
