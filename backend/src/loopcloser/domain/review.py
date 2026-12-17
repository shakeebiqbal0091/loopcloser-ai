"""Review rules (DOMAIN_MODEL §4.5; STATE_TRANSITIONS §7, §10; ADR-025).

Pure rules: which outcomes each review type allows, which keep the review
open, which need an explanation, and which status a commitment-review
outcome leads to. The database enforces the same outcome lists (migration 0002).
"""

from __future__ import annotations

from loopcloser.domain.enums import CommitmentStatus, ReviewOutcome as O, ReviewType
from loopcloser.domain.transitions import RejectionCode, TransitionRejected

ALLOWED_OUTCOMES: dict[ReviewType, frozenset[O]] = {
    ReviewType.CANDIDATE_REVIEW: frozenset({O.PROMOTE, O.NOT_A_COMMITMENT, O.DEFER}),
    ReviewType.COMMITMENT_REVIEW: frozenset({O.CONFIRM, O.REJECT_OR_CANCEL, O.DEFER}),
    ReviewType.COMPLETION_CONFIRMATION: frozenset(
        {O.CONFIRM_COMPLETION, O.REJECT_INSUFFICIENT_EVIDENCE, O.DEFER}),
}

#: Outcomes after which the review stays open (DOMAIN_MODEL §4.5, [R]).
OPEN_OUTCOMES = frozenset({O.DEFER})

#: Commitment-review outcomes that change status, and the status they lead to.
COMMITMENT_REVIEW_TARGET: dict[O, CommitmentStatus] = {
    O.CONFIRM: CommitmentStatus.CONFIRMED,          # T3
    O.REJECT_OR_CANCEL: CommitmentStatus.CANCELLED,  # T4
}


def check_outcome(review_type: ReviewType, outcome: O, explanation: str | None,
                  *, explanation_required: bool = False) -> None:
    """Raise if the outcome is not permitted for the review type, or if a
    required explanation is missing.

    *Mark not a commitment* always needs an explanation (DOMAIN_MODEL §4.5,
    U15). Callers pass explanation_required for other approved cases (C1)."""
    if outcome not in ALLOWED_OUTCOMES.get(review_type, frozenset()):
        raise TransitionRejected(
            RejectionCode.NOT_PERMITTED,
            f"'{outcome}' is not a permitted outcome for a {review_type.value.replace('_', ' ')}.",
        )
    if (outcome == O.NOT_A_COMMITMENT or explanation_required) and not (explanation or "").strip():
        raise TransitionRejected(
            RejectionCode.MISSING_EXPLANATION,
            f"The '{outcome}' decision requires an explanation written by the reviewer.",
        )
