"""Commitment status-transition rules (STATE_TRANSITIONS 1.0.0 §4, §5, §13;
ADR-014; ADR-022).

Deny by default: a transition is allowed only if it appears in TRANSITIONS
and the acting Actor kind is listed for it.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from loopcloser.domain.enums import ActorKind, CommitmentStatus as S

HUMAN = frozenset({ActorKind.HUMAN})
WORKER_OR_HUMAN = frozenset({ActorKind.WORKER, ActorKind.HUMAN})


class Requirement(StrEnum):
    """What must accompany a transition besides the request itself."""

    NONE = "none"
    #: T3: a commitment-review *confirm* Review Decision.
    COMMITMENT_REVIEW_CONFIRM = "commitment_review_confirm"
    #: T4: a commitment-review *reject or cancel* Review Decision.
    COMMITMENT_REVIEW_REJECT = "commitment_review_reject"
    #: T7, T10, T13: a completion-confirmation Review Decision (ADR-014).
    COMPLETION_DECISION = "completion_decision"
    #: T15, T16, T17: a human-written reason (STATE_TRANSITIONS §9).
    HUMAN_REASON = "human_reason"


@dataclass(frozen=True)
class Transition:
    code: str
    from_status: S
    to_status: S
    actors: frozenset[ActorKind]
    requirement: Requirement = Requirement.NONE


#: The permitted transitions. T2 (detected -> confirmed) is intentionally
#: absent: it is not available in the MVP (owner decision 2026-12-15).
TRANSITIONS: tuple[Transition, ...] = (
    Transition("T1", S.DETECTED, S.NEEDS_REVIEW, WORKER_OR_HUMAN),
    Transition("T3", S.NEEDS_REVIEW, S.CONFIRMED, HUMAN, Requirement.COMMITMENT_REVIEW_CONFIRM),
    Transition("T4", S.NEEDS_REVIEW, S.CANCELLED, HUMAN, Requirement.COMMITMENT_REVIEW_REJECT),
    Transition("T5", S.CONFIRMED, S.IN_PROGRESS, HUMAN),
    Transition("T6", S.CONFIRMED, S.WAITING_ON_OTHER, HUMAN),
    Transition("T7", S.CONFIRMED, S.COMPLETED, HUMAN, Requirement.COMPLETION_DECISION),
    Transition("T8", S.CONFIRMED, S.CANCELLED, HUMAN),
    Transition("T9", S.IN_PROGRESS, S.WAITING_ON_OTHER, HUMAN),
    Transition("T10", S.IN_PROGRESS, S.COMPLETED, HUMAN, Requirement.COMPLETION_DECISION),
    Transition("T11", S.IN_PROGRESS, S.CANCELLED, HUMAN),
    Transition("T12", S.WAITING_ON_OTHER, S.IN_PROGRESS, HUMAN),
    Transition("T13", S.WAITING_ON_OTHER, S.COMPLETED, HUMAN, Requirement.COMPLETION_DECISION),
    Transition("T14", S.WAITING_ON_OTHER, S.CANCELLED, HUMAN),
    Transition("T15", S.COMPLETED, S.CONFIRMED, HUMAN, Requirement.HUMAN_REASON),
    # T16 has two possible targets; resolve_transition picks the one allowed
    # by the commitment's history (STATE_TRANSITIONS §9 rules 3-4).
    Transition("T16", S.CANCELLED, S.CONFIRMED, HUMAN, Requirement.HUMAN_REASON),
    Transition("T16", S.CANCELLED, S.NEEDS_REVIEW, HUMAN, Requirement.HUMAN_REASON),
    Transition("T17", S.COMPLETED, S.ARCHIVED, HUMAN, Requirement.HUMAN_REASON),
    Transition("T17", S.CANCELLED, S.ARCHIVED, HUMAN, Requirement.HUMAN_REASON),
)


class RejectionCode(StrEnum):
    """Plain rejection categories (STATE_TRANSITIONS §13)."""

    NOT_PERMITTED = "not_permitted"
    ACTOR_NOT_AUTHORIZED = "actor_not_authorized"
    STALE_STATUS = "stale_status"
    MISSING_DECISION = "missing_decision"
    MISSING_REASON = "missing_reason"
    MISSING_EXPLANATION = "missing_explanation"
    NO_CHANGE = "no_change"
    ALREADY_RESOLVED = "already_resolved"
    ALREADY_PROMOTED = "already_promoted"
    WORKSPACE_MISMATCH = "workspace_mismatch"
    INVALID_INPUT = "invalid_input"


class TransitionRejected(Exception):
    """A rejected domain operation (a status transition, review decision or
    capture). Nothing is changed when it is raised."""

    def __init__(self, code: RejectionCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def resolve_transition(
    *,
    current: S,
    target: S,
    actor: ActorKind,
    ever_confirmed: bool,
    expected_current: S | None = None,
) -> Transition:
    """Return the permitted Transition or raise TransitionRejected.

    ever_confirmed: whether the commitment was `confirmed` at some point in its
    history (decides the T16 target).
    expected_current: the status the requester believed the commitment had; a
    mismatch is rejected rather than applied to a different state (§6.1 item 4).
    """
    if expected_current is not None and expected_current != current:
        raise TransitionRejected(
            RejectionCode.STALE_STATUS,
            f"The commitment is now '{current}', not '{expected_current}'. Reload it and try again.",
        )
    if current == target:
        raise TransitionRejected(
            RejectionCode.NO_CHANGE, f"The commitment is already '{current}'."
        )
    if current == S.DETECTED and target == S.CONFIRMED:
        raise TransitionRejected(
            RejectionCode.NOT_PERMITTED,
            "A direct 'detected' -> 'confirmed' change (T2) is not available. "
            "A detected commitment is confirmed through review (T1 then T3).",
        )
    if current == S.CANCELLED and target in (S.CONFIRMED, S.NEEDS_REVIEW):
        allowed_target = S.CONFIRMED if ever_confirmed else S.NEEDS_REVIEW
        if target != allowed_target:
            raise TransitionRejected(
                RejectionCode.NOT_PERMITTED,
                f"Reopening this cancelled commitment returns it to '{allowed_target}' "
                f"(it was {'previously' if ever_confirmed else 'never'} confirmed).",
            )

    matches = [t for t in TRANSITIONS if t.from_status == current and t.to_status == target]
    if not matches:
        raise TransitionRejected(
            RejectionCode.NOT_PERMITTED,
            f"Changing a commitment from '{current}' to '{target}' is not permitted.",
        )
    transition = matches[0]
    if actor not in transition.actors:
        raise TransitionRejected(
            RejectionCode.ACTOR_NOT_AUTHORIZED,
            f"Only an authorized human user may perform {transition.code} "
            f"('{current}' -> '{target}'); a {actor} actor may not.",
        )
    return transition


class CreationPath(StrEnum):
    """How a commitment enters the lifecycle (STATE_TRANSITIONS §4)."""

    N1_AUTOMATIC_CAPTURE = "N1"
    N3_MANUAL = "N3"
    N4_PROMOTION = "N4"
    N5_RECURRENCE_OCCURRENCE = "N5"


CREATION_RULES: dict[CreationPath, tuple[S, frozenset[ActorKind]]] = {
    CreationPath.N1_AUTOMATIC_CAPTURE: (S.DETECTED, frozenset({ActorKind.WORKER})),
    CreationPath.N3_MANUAL: (S.CONFIRMED, HUMAN),
    CreationPath.N4_PROMOTION: (S.CONFIRMED, HUMAN),
    CreationPath.N5_RECURRENCE_OCCURRENCE: (S.CONFIRMED, HUMAN),
}


def creation_status(path: CreationPath, actor: ActorKind) -> S:
    """Return the starting status for a creation path, or raise if the actor
    may not use it."""
    status, actors = CREATION_RULES[path]
    if actor not in actors:
        raise TransitionRejected(
            RejectionCode.ACTOR_NOT_AUTHORIZED,
            f"A {actor} actor may not create a commitment through {path.value}.",
        )
    return status
