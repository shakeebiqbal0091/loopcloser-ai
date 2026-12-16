"""Deadlines and the derived overdue flag (STATE_TRANSITIONS §3;
DOMAIN_MODEL §4.4; CLAUDE.md §7.3)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from loopcloser.domain.enums import TERMINAL_STATUSES, CommitmentStatus, DeadlineKind


@dataclass(frozen=True)
class Deadline:
    kind: DeadlineKind
    on_date: date | None = None  # for DeadlineKind.DATE
    at_utc: datetime | None = None  # for DeadlineKind.DATETIME (timezone-aware)

    def __post_init__(self) -> None:
        if self.kind == DeadlineKind.DATE and (self.on_date is None or self.at_utc is not None):
            raise ValueError("A date-only deadline needs a date and no time.")
        if self.kind == DeadlineKind.DATETIME:
            if self.at_utc is None or self.on_date is not None:
                raise ValueError("A date-and-time deadline needs an instant and no separate date.")
            if self.at_utc.tzinfo is None:
                raise ValueError("A date-and-time deadline must be timezone-aware.")
        if self.kind == DeadlineKind.NONE and (self.on_date or self.at_utc):
            raise ValueError("A 'none' deadline must not carry a date or time.")


def is_overdue(
    status: CommitmentStatus,
    deadline: Deadline,
    now: datetime,
    workspace_timezone: str,
) -> bool:
    """Overdue is derived: the deadline has passed in the relevant timezone and
    the commitment is not terminal. A date-only deadline passes after the end
    of that date in the workspace's timezone."""
    if now.tzinfo is None:
        raise ValueError("'now' must be timezone-aware.")
    if status in TERMINAL_STATUSES or deadline.kind == DeadlineKind.NONE:
        return False
    if deadline.kind == DeadlineKind.DATETIME:
        assert deadline.at_utc is not None
        return now.astimezone(timezone.utc) > deadline.at_utc.astimezone(timezone.utc)
    assert deadline.on_date is not None
    local_today = now.astimezone(ZoneInfo(workspace_timezone)).date()
    return local_today > deadline.on_date
