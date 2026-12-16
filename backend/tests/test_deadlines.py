"""Unit tests for the derived overdue flag."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from loopcloser.domain.deadlines import Deadline, is_overdue
from loopcloser.domain.enums import CommitmentStatus as S, DeadlineKind

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)


def test_no_deadline_is_never_overdue():
    assert not is_overdue(S.CONFIRMED, Deadline(DeadlineKind.NONE), NOW, "UTC")


def test_datetime_deadline_passed():
    past = Deadline(DeadlineKind.DATETIME, at_utc=datetime(2026, 12, 16, 11, 0, tzinfo=timezone.utc))
    future = Deadline(DeadlineKind.DATETIME, at_utc=datetime(2026, 12, 16, 13, 0, tzinfo=timezone.utc))
    assert is_overdue(S.IN_PROGRESS, past, NOW, "UTC")
    assert not is_overdue(S.IN_PROGRESS, future, NOW, "UTC")


@pytest.mark.parametrize("status", [S.COMPLETED, S.CANCELLED, S.ARCHIVED])
def test_terminal_statuses_are_never_overdue(status):
    past = Deadline(DeadlineKind.DATE, on_date=date(2026, 1, 1))
    assert not is_overdue(status, past, NOW, "UTC")


def test_date_only_deadline_passes_after_the_end_of_that_day_in_the_workspace_timezone():
    due_today_utc = Deadline(DeadlineKind.DATE, on_date=date(2026, 12, 16))
    assert not is_overdue(S.CONFIRMED, due_today_utc, NOW, "UTC")
    # 12:00 UTC is already 17 December in Auckland, so a 16 December deadline has passed there.
    assert is_overdue(S.CONFIRMED, due_today_utc, NOW, "Pacific/Auckland")
    # ...but 16 December has not ended in Los Angeles.
    assert not is_overdue(S.CONFIRMED, due_today_utc, NOW, "America/Los_Angeles")


def test_naive_times_are_rejected_rather_than_guessed():
    with pytest.raises(ValueError):
        Deadline(DeadlineKind.DATETIME, at_utc=datetime(2026, 12, 16, 12, 0))
    with pytest.raises(ValueError):
        is_overdue(S.CONFIRMED, Deadline(DeadlineKind.NONE), datetime(2026, 12, 16), "UTC")
