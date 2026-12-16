"""Fixed vocabularies from the approved design documents."""

from enum import StrEnum


class CommitmentStatus(StrEnum):
    """The eight lifecycle statuses (STATE_TRANSITIONS §3). Overdue is derived,
    never stored, so it is deliberately not a member."""

    DETECTED = "detected"
    NEEDS_REVIEW = "needs_review"
    CONFIRMED = "confirmed"
    IN_PROGRESS = "in_progress"
    WAITING_ON_OTHER = "waiting_on_other"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    ARCHIVED = "archived"


#: Terminal for the overdue calculation (STATE_TRANSITIONS §3, §9, Question D).
TERMINAL_STATUSES = frozenset(
    {CommitmentStatus.COMPLETED, CommitmentStatus.CANCELLED, CommitmentStatus.ARCHIVED}
)


class ActorKind(StrEnum):
    """Who performed an action (DOMAIN_MODEL §4.1)."""

    HUMAN = "human"
    WORKER = "worker"
    SCHEDULER = "scheduler"
    SYSTEM = "system"


class WorkspaceType(StrEnum):
    PERSONAL = "personal"
    PROFESSIONAL = "professional"


class Priority(StrEnum):
    """DOMAIN_MODEL §4.4 priority scale."""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class CommitmentOrigin(StrEnum):
    MANUAL = "manual"
    SOURCE_DERIVED = "source_derived"


class DeadlineKind(StrEnum):
    """DOMAIN_MODEL §4.4: none/unknown, date-only (no invented time), or a
    date and time (UTC instant plus original IANA timezone)."""

    NONE = "none"
    DATE = "date"
    DATETIME = "datetime"


class DeadlineBasis(StrEnum):
    EXPLICIT = "explicit"
    USER_CONFIRMED = "user_confirmed"
    INFERRED = "inferred"
    ABSENT = "absent"


class ReviewType(StrEnum):
    """DOMAIN_MODEL §4.5 review types."""

    CANDIDATE_REVIEW = "candidate_review"
    COMMITMENT_REVIEW = "commitment_review"
    DUPLICATE_CONFLICT = "duplicate_conflict"
    COMPLETION_CONFIRMATION = "completion_confirmation"
    WORKSPACE_TRANSFER = "workspace_transfer"


class ReviewOutcome(StrEnum):
    """Outcomes used so far. Others are added when their review workflows are built."""

    CONFIRM = "confirm"
    REJECT_OR_CANCEL = "reject_or_cancel"
    CONFIRM_COMPLETION = "confirm_completion"
    REJECT_INSUFFICIENT_EVIDENCE = "reject_insufficient_evidence"
    DEFER = "defer"
