"""Confidence routing for Worker extraction results (STATE_TRANSITIONS §6.4;
REVIEW_CONTRACT §4; ADR-025 D3).

A result is automatically captured (N1, a Commitment at `detected`) only when
every condition holds; otherwise it is retained as a Commitment Candidate for
human review. Confidence is a routing signal, never a permission.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum

from loopcloser.domain.enums import MandatoryReviewFlag

CAPTURE_THRESHOLD = 0.90


class Route(StrEnum):
    AUTOMATIC_CAPTURE = "automatic_capture"
    CANDIDATE = "candidate"


@dataclass(frozen=True)
class RoutingDecision:
    route: Route
    confidence: float | None  # the validated score, or None if missing or invalid
    reasons: tuple[str, ...] = field(default_factory=tuple)


def validate_confidence(value: object) -> float | None:
    """Return the score if it is a finite number from 0 to 1, else None.
    Booleans and strings are not scores."""
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return None
    number = float(value)
    if not math.isfinite(number) or not 0.0 <= number <= 1.0:
        return None
    return number


def route_extraction(
    *,
    title: str | None,
    confidence: object,
    flags: frozenset[MandatoryReviewFlag],
    source_available: bool,
) -> RoutingDecision:
    """Decide automatic capture versus Candidate. Every failed condition is
    listed in `reasons` so a reviewer can see why the result needs review.

    The workspace of the source item and the Worker Run are checked by the
    capture service before routing: a cross-workspace source is rejected
    outright, not routed."""
    score = validate_confidence(confidence)
    reasons: list[str] = []
    if not (title or "").strip():
        reasons.append("missing_title")
    if score is None:
        reasons.append("missing_or_invalid_confidence")
    elif score < CAPTURE_THRESHOLD:
        reasons.append("confidence_below_0.90")
    effective_flags = set(flags)
    if not source_available:
        effective_flags.add(MandatoryReviewFlag.INCOMPLETE_SOURCE)
    # Mandatory review conditions override any score (REVIEW_CONTRACT §4).
    reasons.extend(f"mandatory_review:{f.value}" for f in sorted(effective_flags))
    route = Route.CANDIDATE if reasons else Route.AUTOMATIC_CAPTURE
    return RoutingDecision(route=route, confidence=score, reasons=tuple(reasons))
