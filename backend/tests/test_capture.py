"""Automatic capture (N1) versus Candidate routing (ADR-025 D3;
STATE_TRANSITIONS §6.4) and the Worker-only capture service."""

from __future__ import annotations

import math
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from loopcloser.domain.capture import Route, route_extraction, validate_confidence
from loopcloser.domain.enums import ActorKind, DeadlineBasis, MandatoryReviewFlag
from loopcloser.domain.transitions import RejectionCode, TransitionRejected
from loopcloser.persistence.models import (
    Actor,
    AuditEvent,
    Commitment,
    CommitmentCandidate,
    CommitmentSourceLink,
    CommitmentVersion,
    ReviewItem,
)
from loopcloser.services.accounts import (
    SCHEDULER_ACTOR_ID,
    SYSTEM_ACTOR_ID,
    WORKER_ACTOR_ID,
    human_actor,
)
from loopcloser.services.capture import ExtractionResult, record_extraction
from loopcloser.services.sources import start_worker_run
from loopcloser.domain.enums import WorkerCapability


def route(title="Send the report", confidence=0.95, flags=frozenset(), available=True):
    return route_extraction(title=title, confidence=confidence, flags=flags, source_available=available)


# --- pure routing rules ---------------------------------------------------

@pytest.mark.parametrize("score", [0.90, 0.9, 0.95, 1.0, 1, Decimal("0.90")])
def test_scores_at_or_above_threshold_qualify(score):
    assert route(confidence=score).route == Route.AUTOMATIC_CAPTURE


@pytest.mark.parametrize("score", [0.8999, 0.5, 0.0, 0])
def test_scores_below_threshold_route_to_candidate(score):
    r = route(confidence=score)
    assert r.route == Route.CANDIDATE
    assert "confidence_below_0.90" in r.reasons


@pytest.mark.parametrize("score", [None, math.nan, math.inf, -math.inf, -0.1, 1.01, 95,
                                   True, False, "0.95", [0.95]])
def test_missing_invalid_or_out_of_range_scores_never_qualify(score):
    r = route(confidence=score)
    assert r.route == Route.CANDIDATE
    assert r.confidence is None
    assert "missing_or_invalid_confidence" in r.reasons
    assert validate_confidence(score) is None


@pytest.mark.parametrize("title", [None, "", "   "])
def test_missing_title_routes_to_candidate(title):
    r = route(title=title, confidence=0.99)
    assert r.route == Route.CANDIDATE and "missing_title" in r.reasons


@pytest.mark.parametrize("flag", list(MandatoryReviewFlag))
def test_every_mandatory_review_flag_overrides_confidence(flag):
    r = route(confidence=1.0, flags=frozenset({flag}))
    assert r.route == Route.CANDIDATE
    assert f"mandatory_review:{flag.value}" in r.reasons


def test_unavailable_source_is_a_mandatory_review_condition():
    r = route(confidence=1.0, available=False)
    assert r.route == Route.CANDIDATE
    assert "mandatory_review:incomplete_source" in r.reasons


def test_missing_deadline_does_not_block_capture():
    assert route(confidence=0.92).route == Route.AUTOMATIC_CAPTURE


# --- capture service ------------------------------------------------------

def test_qualifying_result_is_captured_at_detected_with_provenance(session, alice, alice_sources):
    source = alice_sources.source()
    out = alice_sources.extract(title="  Send the signed contract ", confidence=0.93, source=source)
    assert out.route == Route.AUTOMATIC_CAPTURE and out.candidate is None
    c = session.get(Commitment, out.commitment.id)
    assert c.status == "detected" and c.origin == "source_derived"
    assert c.title == "Send the signed contract"
    assert c.extraction_confidence == pytest.approx(0.93)
    assert c.worker_run_id == alice_sources.run.id
    assert c.deadline_kind == "none" and c.deadline_basis == DeadlineBasis.ABSENT.value

    v = session.scalars(select(CommitmentVersion).where(CommitmentVersion.commitment_id == c.id)).one()
    assert (v.change_code, v.status, v.actor_id, v.review_decision_id) == ("N1", "detected", WORKER_ACTOR_ID, None)
    link = session.scalars(select(CommitmentSourceLink).where(CommitmentSourceLink.commitment_id == c.id)).one()
    assert (link.source_item_id, link.purpose) == (source.id, "provenance")
    # No Candidate, Review Item or decision on automatic capture.
    assert session.scalar(select(func.count()).select_from(CommitmentCandidate)) == 0
    assert session.scalar(select(func.count()).select_from(ReviewItem)) == 0
    event = session.scalars(select(AuditEvent).where(AuditEvent.action == "commitment_created")).one()
    assert event.actor_id == WORKER_ACTOR_ID
    assert event.details["worker_run_id"] == str(alice_sources.run.id)
    assert event.details["source_item_id"] == str(source.id)


def test_low_confidence_result_becomes_candidate_with_open_review(session, alice, alice_sources):
    out = alice_sources.extract(title="Maybe call the plumber", confidence=0.7,
                                flags=frozenset({MandatoryReviewFlag.AMBIGUOUS_DEADLINE}),
                                deadline_text="sometime next week")
    assert out.route == Route.CANDIDATE and out.commitment is None
    cand = session.get(CommitmentCandidate, out.candidate.id)
    assert cand.extraction_confidence == pytest.approx(0.7)
    assert cand.deadline_text == "sometime next week" and cand.deadline_kind == "none"
    assert "mandatory_review:ambiguous_deadline" in cand.uncertainty["routing_reasons"]
    item = session.get(ReviewItem, out.review_item.id)
    assert (item.review_type, item.candidate_id, item.commitment_id, item.is_open) == \
        ("candidate_review", cand.id, None, True)
    assert item.created_by_actor_id == WORKER_ACTOR_ID
    assert session.scalar(select(func.count()).select_from(Commitment)) == 0


def test_invalid_score_is_stored_as_absent_and_reported(session, alice_sources):
    cand = alice_sources.candidate(title="Pay the invoice", confidence="0.99")
    assert cand.extraction_confidence is None
    assert cand.uncertainty["reported_confidence"] == "'0.99'"
    assert "missing_or_invalid_confidence" in cand.uncertainty["routing_reasons"]


def test_titleless_result_is_kept_as_candidate(session, alice_sources):
    cand = alice_sources.candidate(title="   ", confidence=0.99)
    assert cand.title is None


def test_unavailable_source_routes_to_candidate(session, alice_sources):
    out = alice_sources.extract(confidence=0.99, source=alice_sources.source(availability="unavailable"))
    assert out.route == Route.CANDIDATE


@pytest.mark.parametrize("actor_id", [SCHEDULER_ACTOR_ID, SYSTEM_ACTOR_ID])
def test_scheduler_and_system_cannot_record_extractions_and_are_audited(session, alice, alice_sources, actor_id):
    source = alice_sources.source()
    with pytest.raises(TransitionRejected) as exc:
        record_extraction(session, workspace=alice.personal, actor=session.get(Actor, actor_id),
                          result=ExtractionResult(source_item_id=source.id,
                                                  worker_run_id=alice_sources.run.id,
                                                  title="Anything", confidence=0.99))
    assert exc.value.code == RejectionCode.ACTOR_NOT_AUTHORIZED
    assert session.scalar(select(func.count()).select_from(Commitment)) == 0
    denied = session.scalars(select(AuditEvent).where(AuditEvent.action == "denied_operation")).one()
    assert denied.actor_id == actor_id and denied.outcome == "denied"


def test_humans_cannot_record_extractions(session, alice, alice_sources):
    source = alice_sources.source()
    with pytest.raises(TransitionRejected) as exc:
        record_extraction(session, workspace=alice.personal, actor=human_actor(session, alice.user.id),
                          result=ExtractionResult(source_item_id=source.id,
                                                  worker_run_id=alice_sources.run.id,
                                                  title="Anything", confidence=0.99))
    assert exc.value.code == RejectionCode.ACTOR_NOT_AUTHORIZED
    assert session.scalar(select(func.count()).select_from(Commitment)) == 0


def test_cross_workspace_source_is_rejected(session, alice, bob_sources, alice_sources):
    bobs_source = bob_sources.source()
    with pytest.raises(TransitionRejected) as exc:
        record_extraction(session, workspace=alice.personal, actor=session.get(Actor, WORKER_ACTOR_ID),
                          result=ExtractionResult(source_item_id=bobs_source.id,
                                                  worker_run_id=alice_sources.run.id,
                                                  title="Leak", confidence=0.99))
    assert exc.value.code == RejectionCode.WORKSPACE_MISMATCH
    assert session.scalar(select(func.count()).select_from(Commitment)) == 0
    assert session.scalar(select(func.count()).select_from(CommitmentCandidate)) == 0


def test_source_from_users_other_workspace_is_rejected(session, alice, alice_sources):
    """Personal and Professional are isolated even for the same user."""
    with pytest.raises(TransitionRejected) as exc:
        record_extraction(session, workspace=alice.professional,
                          actor=session.get(Actor, WORKER_ACTOR_ID),
                          result=ExtractionResult(source_item_id=alice_sources.source().id,
                                                  worker_run_id=alice_sources.run.id,
                                                  title="Leak", confidence=0.99))
    assert exc.value.code == RejectionCode.WORKSPACE_MISMATCH


def test_cross_workspace_worker_run_is_rejected(session, alice, alice_sources, bob_sources):
    with pytest.raises(TransitionRejected) as exc:
        record_extraction(session, workspace=alice.personal, actor=session.get(Actor, WORKER_ACTOR_ID),
                          result=ExtractionResult(source_item_id=alice_sources.source().id,
                                                  worker_run_id=bob_sources.run.id,
                                                  title="Leak", confidence=0.99))
    assert exc.value.code == RejectionCode.WORKSPACE_MISMATCH


def test_only_capture_runs_produce_extractions(session, alice, alice_sources):
    run = start_worker_run(session, workspace=alice.personal,
                           capability=WorkerCapability.COMMITMENT_MONITORING)
    with pytest.raises(TransitionRejected) as exc:
        record_extraction(session, workspace=alice.personal, actor=session.get(Actor, WORKER_ACTOR_ID),
                          result=ExtractionResult(source_item_id=alice_sources.source().id,
                                                  worker_run_id=run.id, title="X", confidence=0.99))
    assert exc.value.code == RejectionCode.INVALID_INPUT


def test_capture_is_not_exposed_over_http(client):
    paths = client.app.openapi()["paths"]
    assert not any("capture" in p or "extraction" in p for p in paths)
    assert "post" not in paths["/workspaces/{workspace_id}/candidates"]


def test_worker_actor_is_the_only_capturer_in_the_actor_table(session):
    assert session.get(Actor, WORKER_ACTOR_ID).kind == ActorKind.WORKER


def test_demo_review_command_creates_one_capture_and_one_candidate(session, capsys):
    from loopcloser.devtools import demo_review

    demo_review()
    session.expire_all()
    assert [c.status for c in session.scalars(select(Commitment))] == ["detected"]
    cand = session.scalars(select(CommitmentCandidate)).one()
    assert cand.title.startswith("[demo]")
    assert "candidate" in capsys.readouterr().out
