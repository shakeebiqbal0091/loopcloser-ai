"""Request and response shapes (Pydantic). These generate the API contract
shown at /docs and /openapi.json."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from loopcloser.domain.enums import CommitmentStatus, Priority, ReviewOutcome


class WorkspaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    type: str
    timezone: str


class DeadlineIn(BaseModel):
    """A date-only deadline (`kind: date`, `date`) or an exact moment
    (`kind: datetime`, `at` with its UTC offset, plus the IANA `timezone` it
    was given in). Nothing is guessed: an exact moment without an offset or
    timezone is rejected."""

    kind: Literal["date", "datetime"]
    date: dt.date | None = None
    at: dt.datetime | None = None
    timezone: str | None = Field(default=None, examples=["Asia/Karachi"])
    text: str | None = Field(default=None, max_length=300,
                             description="The deadline in the user's own words")

    @model_validator(mode="after")
    def _shape(self) -> "DeadlineIn":
        if self.kind == "date":
            if self.date is None or self.at is not None:
                raise ValueError("a date-only deadline needs 'date' and no 'at'")
        else:
            if self.at is None or self.date is not None:
                raise ValueError("a date-and-time deadline needs 'at' and no 'date'")
            if self.at.tzinfo is None:
                raise ValueError("'at' must include a UTC offset, e.g. 2026-12-20T17:00:00+05:00")
            if not self.timezone:
                raise ValueError("a date-and-time deadline needs its IANA 'timezone'")
        if self.timezone is not None:
            try:
                ZoneInfo(self.timezone)
            except (ZoneInfoNotFoundError, ValueError):
                raise ValueError(f"unknown timezone '{self.timezone}'") from None
        return self


class CommitmentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=5000)
    priority: Priority = Priority.NORMAL
    deadline: DeadlineIn | None = None

    @field_validator("title")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("title must not be blank")
        return v.strip()


class DeadlineOut(BaseModel):
    kind: str
    date: dt.date | None
    at: dt.datetime | None
    timezone: str | None
    text: str | None
    basis: str


class CommitmentOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str
    description: str | None
    status: CommitmentStatus
    priority: Priority
    origin: str
    deadline: DeadlineOut
    overdue: bool = Field(description="Derived from the deadline and status; never stored")
    extraction_confidence: float | None = Field(
        default=None, description="Set only for commitments derived from a source")
    current_version: int
    created_at: dt.datetime
    updated_at: dt.datetime


class TransitionIn(BaseModel):
    to_status: CommitmentStatus
    expected_status: CommitmentStatus = Field(
        description="The status you saw. If it has changed since, the request is rejected."
    )
    reason: str | None = Field(default=None, max_length=2000,
                               description="Required to reopen or archive")


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    version_number: int
    status: str
    previous_status: str | None
    change_code: str
    actor_id: uuid.UUID
    reason: str
    review_decision_id: uuid.UUID | None
    snapshot: dict[str, Any]
    created_at: dt.datetime


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    occurred_at: dt.datetime
    actor_id: uuid.UUID
    action: str
    outcome: str
    details: dict[str, Any]


class HistoryOut(BaseModel):
    versions: list[VersionOut]
    audit_events: list[AuditEventOut]


class ErrorOut(BaseModel):
    code: str
    message: str


class ReviewItemOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    review_type: str
    commitment_id: uuid.UUID | None
    candidate_id: uuid.UUID | None
    open: bool = Field(description="Open while undecided or deferred")
    current_outcome: str | None
    created_at: dt.datetime


class CandidateOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str | None
    description: str | None
    priority: Priority
    deadline: DeadlineOut
    extraction_confidence: float | None
    uncertainty: dict[str, Any] = Field(description="Why the result needs review")
    source_item_id: uuid.UUID
    worker_run_id: uuid.UUID
    review_state: Literal["awaiting_review", "deferred", "promoted", "not_a_commitment"] = Field(
        description="Derived from the candidate's review; a candidate has no lifecycle status")
    review_item_id: uuid.UUID | None
    promoted_commitment_id: uuid.UUID | None
    created_at: dt.datetime


CANDIDATE_OUTCOMES = (ReviewOutcome.PROMOTE, ReviewOutcome.NOT_A_COMMITMENT, ReviewOutcome.DEFER)
COMMITMENT_REVIEW_OUTCOMES = (ReviewOutcome.CONFIRM, ReviewOutcome.REJECT_OR_CANCEL, ReviewOutcome.DEFER)


class CandidateDecisionIn(BaseModel):
    outcome: Literal["promote", "not_a_commitment", "defer"]
    explanation: str | None = Field(default=None, max_length=2000,
                                    description="Required for not_a_commitment")


class CandidateDecisionOut(BaseModel):
    candidate: CandidateOut
    decision_id: uuid.UUID
    commitment: CommitmentOut | None = Field(description="The commitment created by promotion")


class CommitmentReviewDecisionIn(BaseModel):
    outcome: Literal["confirm", "reject_or_cancel", "defer"]
    expected_status: Literal["detected", "needs_review"] = Field(
        description="The status you saw. If it has changed since, the request is rejected.")
    explanation: str | None = Field(
        default=None, max_length=2000,
        description="Required to reject a 'detected' commitment (C1)")


class CommitmentReviewDecisionOut(BaseModel):
    commitment: CommitmentOut
    review_item: ReviewItemOut
    decision_id: uuid.UUID
