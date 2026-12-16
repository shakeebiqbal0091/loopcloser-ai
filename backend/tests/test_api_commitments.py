"""Integration tests: API + PostgreSQL, through the real HTTP layer."""

from __future__ import annotations

from sqlalchemy import select

from loopcloser.persistence.models import AuditEvent, ReviewDecision, ReviewItem


def create(client, person, title="Send the revised logo to Sara", **extra):
    r = client.post(f"/workspaces/{person.personal.id}/commitments",
                    json={"title": title, **extra}, headers=person.headers)
    assert r.status_code == 201, r.text
    return r.json()


def move(client, person, c, to, expected=None, reason=None, ws=None):
    ws = ws or person.personal
    body = {"to_status": to, "expected_status": expected or c["status"]}
    if reason is not None:
        body["reason"] = reason
    return client.post(f"/workspaces/{ws.id}/commitments/{c['id']}/transitions",
                       json=body, headers=person.headers)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_lists_my_two_workspaces(client, alice):
    r = client.get("/me/workspaces", headers=alice.headers)
    assert sorted(w["type"] for w in r.json()) == ["personal", "professional"]


def test_manual_commitment_starts_confirmed_with_version_and_audit(client, alice):
    c = create(client, alice, priority="high",
               deadline={"kind": "date", "date": "2026-12-20", "text": "by Sunday"})
    assert c["status"] == "confirmed"
    assert c["origin"] == "manual"
    assert c["priority"] == "high"
    assert c["deadline"] == {"kind": "date", "date": "2026-12-20", "at": None, "timezone": None,
                             "text": "by Sunday", "basis": "user_confirmed"}
    assert c["current_version"] == 1

    h = client.get(f"/workspaces/{alice.personal.id}/commitments/{c['id']}/history",
                   headers=alice.headers).json()
    assert [(v["change_code"], v["status"]) for v in h["versions"]] == [("N3", "confirmed")]
    assert [e["action"] for e in h["audit_events"]] == ["commitment_created"]


def test_datetime_deadline_requires_offset_and_timezone(client, alice):
    url = f"/workspaces/{alice.personal.id}/commitments"
    bad = [
        {"kind": "datetime", "at": "2026-12-20T17:00:00", "timezone": "Asia/Karachi"},  # no offset
        {"kind": "datetime", "at": "2026-12-20T17:00:00+05:00"},  # no timezone
        {"kind": "datetime", "at": "2026-12-20T17:00:00+05:00", "timezone": "Mars/Base"},
        {"kind": "date"},
    ]
    for deadline in bad:
        r = client.post(url, json={"title": "x", "deadline": deadline}, headers=alice.headers)
        assert r.status_code == 422, deadline
    ok = client.post(url, json={"title": "x", "deadline": {
        "kind": "datetime", "at": "2026-12-20T17:00:00+05:00", "timezone": "Asia/Karachi"}},
        headers=alice.headers)
    assert ok.status_code == 201
    assert ok.json()["deadline"]["at"] in ("2026-12-20T12:00:00Z", "2026-12-20T12:00:00+00:00")


def test_overdue_is_derived(client, alice):
    past = create(client, alice, title="Old", deadline={"kind": "date", "date": "2020-01-01"})
    future = create(client, alice, title="New", deadline={"kind": "date", "date": "2099-01-01"})
    assert past["overdue"] is True
    assert future["overdue"] is False
    done = move(client, alice, past, "completed").json()
    assert done["overdue"] is False


def test_full_lifecycle_and_history(client, alice, session):
    c = create(client, alice)
    for to in ("in_progress", "waiting_on_other", "in_progress", "completed"):
        r = move(client, alice, c, to)
        assert r.status_code == 200, r.text
        c = r.json()
    assert c["status"] == "completed"
    assert c["current_version"] == 5

    h = client.get(f"/workspaces/{alice.personal.id}/commitments/{c['id']}/history",
                   headers=alice.headers).json()
    assert [v["change_code"] for v in h["versions"]] == ["N3", "T5", "T9", "T12", "T10"]
    assert [v["previous_status"] for v in h["versions"]] == [
        None, "confirmed", "in_progress", "waiting_on_other", "in_progress"]
    status_events = [e for e in h["audit_events"] if e["action"] == "commitment_status_changed"]
    assert len(status_events) == 4

    # Completion left a human completion decision (ADR-014), referenced by the version.
    completed_version = h["versions"][-1]
    decision = session.get(ReviewDecision, completed_version["review_decision_id"])
    assert decision.outcome == "confirm_completion"
    assert decision.decided_by_user_id == alice.user.id
    item = session.get(ReviewItem, decision.review_item_id)
    assert item.review_type == "completion_confirmation"
    assert session.scalar(select(AuditEvent).where(
        AuditEvent.action == "review_decision_recorded", AuditEvent.subject_id == decision.id))


def test_forbidden_transition_changes_nothing(client, alice):
    c = move(client, alice, create(client, alice), "completed").json()
    r = move(client, alice, c, "in_progress")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "not_permitted"
    after = client.get(f"/workspaces/{alice.personal.id}/commitments/{c['id']}",
                       headers=alice.headers).json()
    assert after["status"] == "completed"
    assert after["current_version"] == c["current_version"]


def test_stale_expected_status_is_rejected(client, alice):
    c = create(client, alice)
    move(client, alice, c, "in_progress")
    r = move(client, alice, c, "completed", expected="confirmed")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "stale_status"


def test_reopen_and_archive_need_a_reason_and_archive_is_final(client, alice):
    c = move(client, alice, create(client, alice), "completed").json()
    r = move(client, alice, c, "confirmed")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "missing_reason"
    r = move(client, alice, c, "confirmed", reason="   ")
    assert r.status_code == 422

    c = move(client, alice, c, "confirmed", reason="Client asked for another revision").json()
    assert c["status"] == "confirmed"
    c = move(client, alice, c, "cancelled").json()
    c = move(client, alice, c, "archived", reason="No longer relevant").json()
    assert c["status"] == "archived"
    for to in ("confirmed", "cancelled", "completed"):
        assert move(client, alice, c, to, reason="try").status_code == 409


def test_reopening_a_cancelled_previously_confirmed_commitment_returns_to_confirmed(client, alice):
    c = move(client, alice, create(client, alice), "cancelled").json()
    assert move(client, alice, c, "needs_review", reason="x").status_code == 409
    c = move(client, alice, c, "confirmed", reason="Still needed after all").json()
    assert c["status"] == "confirmed"


def test_same_status_makes_no_change(client, alice):
    c = create(client, alice)
    r = move(client, alice, c, "confirmed")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "no_change"


def test_unknown_status_value_is_rejected(client, alice):
    c = create(client, alice)
    assert move(client, alice, c, "overdue").status_code == 422
