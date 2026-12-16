"""Unit tests for the shared transition rules (STATE_TRANSITIONS 1.0.0)."""

from __future__ import annotations

import itertools

import pytest

from loopcloser.domain.enums import ActorKind, CommitmentStatus as S
from loopcloser.domain.transitions import (
    CreationPath,
    RejectionCode,
    Requirement,
    TransitionRejected,
    creation_status,
    resolve_transition,
)

# (from, to, code, ever_confirmed) for every permitted transition in §4.
PERMITTED = [
    (S.DETECTED, S.NEEDS_REVIEW, "T1", False),
    (S.NEEDS_REVIEW, S.CONFIRMED, "T3", False),
    (S.NEEDS_REVIEW, S.CANCELLED, "T4", False),
    (S.CONFIRMED, S.IN_PROGRESS, "T5", True),
    (S.CONFIRMED, S.WAITING_ON_OTHER, "T6", True),
    (S.CONFIRMED, S.COMPLETED, "T7", True),
    (S.CONFIRMED, S.CANCELLED, "T8", True),
    (S.IN_PROGRESS, S.WAITING_ON_OTHER, "T9", True),
    (S.IN_PROGRESS, S.COMPLETED, "T10", True),
    (S.IN_PROGRESS, S.CANCELLED, "T11", True),
    (S.WAITING_ON_OTHER, S.IN_PROGRESS, "T12", True),
    (S.WAITING_ON_OTHER, S.COMPLETED, "T13", True),
    (S.WAITING_ON_OTHER, S.CANCELLED, "T14", True),
    (S.COMPLETED, S.CONFIRMED, "T15", True),
    (S.CANCELLED, S.CONFIRMED, "T16", True),
    (S.CANCELLED, S.NEEDS_REVIEW, "T16", False),
    (S.COMPLETED, S.ARCHIVED, "T17", True),
    (S.CANCELLED, S.ARCHIVED, "T17", True),
]
PERMITTED_PAIRS = {(f, t) for f, t, _, _ in PERMITTED}


@pytest.mark.parametrize(("current", "target", "code", "ever_confirmed"), PERMITTED)
def test_human_may_perform_every_permitted_transition(current, target, code, ever_confirmed):
    t = resolve_transition(current=current, target=target, actor=ActorKind.HUMAN,
                           ever_confirmed=ever_confirmed)
    assert t.code == code


ALL_PAIRS = [(f, t) for f, t in itertools.product(S, S) if f != t and (f, t) not in PERMITTED_PAIRS]


@pytest.mark.parametrize(("current", "target"), ALL_PAIRS)
def test_every_unlisted_transition_is_rejected(current, target):
    for ever_confirmed in (False, True):
        with pytest.raises(TransitionRejected) as exc:
            resolve_transition(current=current, target=target, actor=ActorKind.HUMAN,
                               ever_confirmed=ever_confirmed)
        assert exc.value.code == RejectionCode.NOT_PERMITTED


def test_direct_t2_detected_to_confirmed_is_rejected_for_everyone():
    for actor in ActorKind:
        with pytest.raises(TransitionRejected) as exc:
            resolve_transition(current=S.DETECTED, target=S.CONFIRMED, actor=actor,
                               ever_confirmed=False)
        assert exc.value.code == RejectionCode.NOT_PERMITTED
        assert "T2" in exc.value.message


def test_archived_is_final():
    for target in S:
        if target == S.ARCHIVED:
            continue
        with pytest.raises(TransitionRejected):
            resolve_transition(current=S.ARCHIVED, target=target, actor=ActorKind.HUMAN,
                               ever_confirmed=True)


@pytest.mark.parametrize(("current", "target", "code", "ever_confirmed"), PERMITTED)
def test_worker_may_only_perform_t1(current, target, code, ever_confirmed):
    if code == "T1":
        assert resolve_transition(current=current, target=target, actor=ActorKind.WORKER,
                                  ever_confirmed=ever_confirmed).code == "T1"
        return
    with pytest.raises(TransitionRejected) as exc:
        resolve_transition(current=current, target=target, actor=ActorKind.WORKER,
                           ever_confirmed=ever_confirmed)
    assert exc.value.code == RejectionCode.ACTOR_NOT_AUTHORIZED


@pytest.mark.parametrize("actor", [ActorKind.SCHEDULER, ActorKind.SYSTEM])
@pytest.mark.parametrize(("current", "target", "code", "ever_confirmed"), PERMITTED)
def test_scheduler_and_system_have_no_status_operations(actor, current, target, code, ever_confirmed):
    with pytest.raises(TransitionRejected) as exc:
        resolve_transition(current=current, target=target, actor=actor, ever_confirmed=ever_confirmed)
    assert exc.value.code == RejectionCode.ACTOR_NOT_AUTHORIZED


def test_completion_always_requires_a_human_completion_decision():
    for current in (S.CONFIRMED, S.IN_PROGRESS, S.WAITING_ON_OTHER):
        t = resolve_transition(current=current, target=S.COMPLETED, actor=ActorKind.HUMAN,
                               ever_confirmed=True)
        assert t.requirement == Requirement.COMPLETION_DECISION


def test_reopen_and_archive_require_a_human_reason():
    for current, target, ever in [(S.COMPLETED, S.CONFIRMED, True), (S.CANCELLED, S.CONFIRMED, True),
                                  (S.CANCELLED, S.NEEDS_REVIEW, False), (S.COMPLETED, S.ARCHIVED, True),
                                  (S.CANCELLED, S.ARCHIVED, True)]:
        t = resolve_transition(current=current, target=target, actor=ActorKind.HUMAN, ever_confirmed=ever)
        assert t.requirement == Requirement.HUMAN_REASON


def test_reopening_cancelled_returns_to_the_target_its_history_allows():
    with pytest.raises(TransitionRejected) as exc:
        resolve_transition(current=S.CANCELLED, target=S.CONFIRMED, actor=ActorKind.HUMAN,
                           ever_confirmed=False)
    assert exc.value.code == RejectionCode.NOT_PERMITTED
    with pytest.raises(TransitionRejected):
        resolve_transition(current=S.CANCELLED, target=S.NEEDS_REVIEW, actor=ActorKind.HUMAN,
                           ever_confirmed=True)


def test_stale_expected_status_is_rejected():
    with pytest.raises(TransitionRejected) as exc:
        resolve_transition(current=S.IN_PROGRESS, target=S.COMPLETED, actor=ActorKind.HUMAN,
                           ever_confirmed=True, expected_current=S.CONFIRMED)
    assert exc.value.code == RejectionCode.STALE_STATUS


def test_same_status_is_no_change():
    with pytest.raises(TransitionRejected) as exc:
        resolve_transition(current=S.CONFIRMED, target=S.CONFIRMED, actor=ActorKind.HUMAN,
                           ever_confirmed=True)
    assert exc.value.code == RejectionCode.NO_CHANGE


def test_creation_rules():
    assert creation_status(CreationPath.N3_MANUAL, ActorKind.HUMAN) == S.CONFIRMED
    assert creation_status(CreationPath.N1_AUTOMATIC_CAPTURE, ActorKind.WORKER) == S.DETECTED
    for path in (CreationPath.N3_MANUAL, CreationPath.N4_PROMOTION, CreationPath.N5_RECURRENCE_OCCURRENCE):
        for actor in (ActorKind.WORKER, ActorKind.SCHEDULER, ActorKind.SYSTEM):
            with pytest.raises(TransitionRejected):
                creation_status(path, actor)
    with pytest.raises(TransitionRejected):
        creation_status(CreationPath.N1_AUTOMATIC_CAPTURE, ActorKind.HUMAN)
