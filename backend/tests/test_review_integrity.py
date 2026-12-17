"""Database-level guards added by migration 0002. These write directly with
SQL, bypassing the services, to prove the database itself refuses bad data."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

from loopcloser.services.accounts import WORKER_ACTOR_ID, human_actor
from loopcloser.services.commitments import NewCommitment, create_manual_commitment


def run(session, sql, **params):
    session.execute(text(sql), params)
    session.flush()


def rejects(session, sql, match, error=DBAPIError, **params):
    with pytest.raises(error, match=match):
        run(session, sql, **params)
    session.rollback()


ITEM = ("INSERT INTO review_items (id, workspace_id, review_type, commitment_id, candidate_id, "
        "created_by_actor_id, created_at) VALUES (gen_random_uuid(), :ws, :type, :c, :cand, :actor, now())")
DECISION = ("INSERT INTO review_decisions (id, workspace_id, review_item_id, outcome, decided_by_user_id, "
            "actor_id, explanation, supersedes_decision_id, details, decided_at) VALUES "
            "(:id, :ws, :item, :outcome, :user, :actor, 'x', :sup, '{}', now())")


@pytest.fixture
def manual(session, alice):
    return create_manual_commitment(session, workspace=alice.personal,
                                    actor=human_actor(session, alice.user.id),
                                    data=NewCommitment(title="Manual"))


@pytest.fixture
def open_review(client, session, alice, alice_sources):
    c = alice_sources.detected()
    client.post(f"/workspaces/{alice.personal.id}/commitments/{c.id}/transitions", headers=alice.headers,
                json={"to_status": "needs_review", "expected_status": "detected"})
    item_id = session.execute(text("SELECT id FROM review_items WHERE commitment_id = :c"), {"c": c.id}).scalar()
    return c, item_id


# --- review item subjects ---------------------------------------------------

def test_review_item_needs_exactly_one_matching_subject(session, alice, alice_sources, manual):
    cand = alice_sources.candidate()
    actor = human_actor(session, alice.user.id).id
    ws = alice.personal.id
    for kind, c, cd in [("commitment_review", manual.id, cand.id),   # two subjects
                        ("commitment_review", None, None),           # none
                        ("commitment_review", None, cand.id),        # wrong subject kind
                        ("candidate_review", manual.id, None),
                        ("completion_confirmation", None, cand.id),
                        ("duplicate_conflict", manual.id, None),     # type not built yet
                        ("workspace_transfer", manual.id, None)]:
        rejects(session, ITEM, "review_subject_matches_type", IntegrityError,
                ws=ws, type=kind, c=c, cand=cd, actor=actor)


def test_review_item_subject_must_be_in_the_same_workspace(session, alice, bob, alice_sources, manual):
    # A candidate with no review yet, written directly, so only the
    # workspace foreign key can refuse the cross-workspace review below.
    cand_id = uuid.uuid4()
    run(session, "INSERT INTO commitment_candidates (id, workspace_id, source_item_id, worker_run_id, "
        "priority, deadline_kind, deadline_basis, uncertainty, created_at) VALUES "
        "(:id, :ws, :src, :run, 'normal', 'none', 'absent', '{}', now())",
        id=cand_id, ws=alice.personal.id, src=alice_sources.source().id, run=alice_sources.run.id)
    session.commit()
    actor = human_actor(session, bob.user.id).id
    rejects(session, ITEM, "foreign key", IntegrityError, ws=bob.personal.id, type="commitment_review",
            c=manual.id, cand=None, actor=actor)
    rejects(session, ITEM, "foreign key", IntegrityError, ws=bob.personal.id, type="candidate_review",
            c=None, cand=cand_id, actor=actor)


def test_at_most_one_open_commitment_review_per_commitment(session, alice, open_review):
    c, _ = open_review
    rejects(session, ITEM, "one_open_commitment_review", IntegrityError, ws=alice.personal.id,
            type="commitment_review", c=c.id, cand=None, actor=WORKER_ACTOR_ID)


def test_one_review_per_candidate(session, alice, alice_sources):
    cand = alice_sources.candidate()
    rejects(session, ITEM, "one_candidate_review_per_candidate", IntegrityError, ws=alice.personal.id,
            type="candidate_review", c=None, cand=cand.id, actor=WORKER_ACTOR_ID)


def test_review_items_cannot_be_reopened_rewritten_or_deleted(session, alice, open_review, manual):
    _, item = open_review
    rejects(session, "UPDATE review_items SET is_open = false WHERE id = :i", "only through a review decision",
            i=item)
    rejects(session, "UPDATE review_items SET commitment_id = :c WHERE id = :i", "cannot change",
            c=manual.id, i=item)
    rejects(session, "DELETE FROM review_items WHERE id = :i", "cannot be deleted", i=item)


# --- review decisions --------------------------------------------------------

def test_decisions_must_be_made_by_the_named_human(session, alice, bob, open_review):
    _, item = open_review
    ws, alice_actor = alice.personal.id, human_actor(session, alice.user.id).id
    rejects(session, DECISION, "only by the human user", id=uuid.uuid4(), ws=ws, item=item,
            outcome="confirm", user=alice.user.id, actor=WORKER_ACTOR_ID, sup=None)
    rejects(session, DECISION, "only by the human user", id=uuid.uuid4(), ws=ws, item=item,
            outcome="confirm", user=bob.user.id, actor=alice_actor, sup=None)


@pytest.mark.parametrize("outcome", ["promote", "not_a_commitment", "confirm_completion"])
def test_decision_outcome_must_match_review_type(session, alice, open_review, outcome):
    _, item = open_review
    rejects(session, DECISION, "not permitted", id=uuid.uuid4(), ws=alice.personal.id, item=item,
            outcome=outcome, user=alice.user.id, actor=human_actor(session, alice.user.id).id, sup=None)


def test_unknown_outcomes_are_rejected(session, alice, open_review):
    """Refused by the decision trigger (and by the review_outcome check behind it)."""
    _, item = open_review
    rejects(session, DECISION, "not permitted", id=uuid.uuid4(), ws=alice.personal.id,
            item=item, outcome="approve_everything", user=alice.user.id,
            actor=human_actor(session, alice.user.id).id, sup=None)


def test_decision_chain_and_resolution_are_enforced(session, alice, open_review):
    _, item = open_review
    ws, actor = alice.personal.id, human_actor(session, alice.user.id).id
    first = uuid.uuid4()
    run(session, DECISION, id=first, ws=ws, item=item, outcome="defer", user=alice.user.id, actor=actor, sup=None)
    # A new decision must supersede the current one.
    rejects(session, DECISION, "must supersede", id=uuid.uuid4(), ws=ws, item=item, outcome="defer",
            user=alice.user.id, actor=actor, sup=None)
    run(session, DECISION, id=first, ws=ws, item=item, outcome="defer", user=alice.user.id, actor=actor, sup=None)
    second = uuid.uuid4()
    run(session, DECISION, id=second, ws=ws, item=item, outcome="confirm", user=alice.user.id, actor=actor,
        sup=first)
    assert session.execute(text("SELECT is_open FROM review_items WHERE id = :i"), {"i": item}).scalar() is False
    # Resolved: no further decisions (no reconsideration in M2b).
    rejects(session, DECISION, "already resolved", id=uuid.uuid4(), ws=ws, item=item, outcome="defer",
            user=alice.user.id, actor=actor, sup=second)


def test_decisions_are_append_only(session, client, alice, open_review):
    c, _ = open_review
    client.post(f"/workspaces/{alice.personal.id}/commitments/{c.id}/review-decisions", headers=alice.headers,
                json={"outcome": "confirm", "expected_status": "needs_review"})
    rejects(session, "UPDATE review_decisions SET outcome = 'reject_or_cancel'", "append-only")
    rejects(session, "DELETE FROM review_decisions", "append-only")


# --- candidates and provenance ----------------------------------------------

def test_candidates_are_never_edited_or_deleted(session, alice_sources):
    cand = alice_sources.candidate()
    rejects(session, "UPDATE commitment_candidates SET title = 'changed' WHERE id = :i", "never edited", i=cand.id)
    rejects(session, "UPDATE commitment_candidates SET extraction_confidence = 0.99 WHERE id = :i",
            "never edited", i=cand.id)
    rejects(session, "DELETE FROM commitment_candidates WHERE id = :i", "cannot be deleted", i=cand.id)


def test_promotion_is_recorded_once_and_cannot_be_changed(session, client, alice, alice_sources, manual):
    cand = alice_sources.candidate()
    client.post(f"/workspaces/{alice.personal.id}/candidates/{cand.id}/decisions", headers=alice.headers,
                json={"outcome": "promote"})
    rejects(session, "UPDATE commitment_candidates SET promoted_commitment_id = :c WHERE id = :i",
            "promoted only once", c=manual.id, i=cand.id)
    rejects(session, "UPDATE commitment_candidates SET promoted_commitment_id = NULL WHERE id = :i",
            "promoted only once", i=cand.id)


def test_two_candidates_cannot_promote_into_one_commitment(session, alice_sources, manual):
    a, b = alice_sources.candidate("A"), alice_sources.candidate("B")
    run(session, "UPDATE commitment_candidates SET promoted_commitment_id = :c WHERE id = :i", c=manual.id, i=a.id)
    rejects(session, "UPDATE commitment_candidates SET promoted_commitment_id = :c WHERE id = :i",
            "promoted_commitment_id", IntegrityError, c=manual.id, i=b.id)


def test_candidate_cannot_promote_into_another_workspace(session, alice_sources, bob, client):
    r = client.post(f"/workspaces/{bob.personal.id}/commitments", headers=bob.headers, json={"title": "Bob's"})
    cand = alice_sources.candidate()
    rejects(session, "UPDATE commitment_candidates SET promoted_commitment_id = :c WHERE id = :i",
            "foreign key", IntegrityError, c=r.json()["id"], i=cand.id)


def test_candidate_source_must_be_in_the_same_workspace(session, alice, alice_sources, bob_sources):
    rejects(session, "INSERT INTO commitment_candidates (id, workspace_id, source_item_id, worker_run_id, "
            "priority, deadline_kind, deadline_basis, uncertainty, created_at) VALUES "
            "(gen_random_uuid(), :ws, :src, :run, 'normal', 'none', 'absent', '{}', now())",
            "foreign key", IntegrityError, ws=alice.personal.id, src=bob_sources.source().id,
            run=alice_sources.run.id)


def test_source_links_are_append_only_and_same_workspace(session, alice, alice_sources, bob_sources, manual):
    c = alice_sources.detected()
    rejects(session, "UPDATE commitment_source_links SET purpose = 'context'", "append-only")
    rejects(session, "DELETE FROM commitment_source_links", "append-only")
    rejects(session, "INSERT INTO commitment_source_links (id, workspace_id, commitment_id, source_item_id, "
            "purpose, created_at) VALUES (gen_random_uuid(), :ws, :c, :src, 'context', now())",
            "foreign key", IntegrityError, ws=alice.personal.id, c=c.id, src=bob_sources.source().id)


def test_confidence_must_be_between_zero_and_one(session, manual):
    rejects(session, "UPDATE commitments SET extraction_confidence = 1.5 WHERE id = :i",
            "commitment_confidence_range", IntegrityError, i=manual.id)


def test_source_items_belong_to_their_connections_workspace(session, alice, bob_sources):
    rejects(session, "INSERT INTO source_items (id, workspace_id, connection_id, provider, provider_message_id, "
            "availability, created_at) VALUES (gen_random_uuid(), :ws, :conn, 'gmail', 'm1', 'available', now())",
            "foreign key", IntegrityError, ws=alice.personal.id, conn=bob_sources.connection.id)


def test_connections_store_no_credentials(session):
    cols = set(session.execute(text(
        "SELECT column_name FROM information_schema.columns WHERE table_name = 'gmail_connections'")).scalars())
    assert cols == {"id", "workspace_id", "account_label", "created_at"}


# --- version -> decision workspace (migration 0003) ---------------------------

VERSION = ("INSERT INTO commitment_versions (id, workspace_id, commitment_id, version_number, status, "
           "previous_status, change_code, actor_id, reason, review_decision_id, snapshot, created_at) "
           "VALUES (gen_random_uuid(), :ws, :c, 99, 'confirmed', 'confirmed', 'T3', :actor, 'x', :d, '{}', now())")


@pytest.fixture
def alice_decision(client, session, alice, manual):
    """A completion decision in Alice's personal workspace (direct user completion)."""
    r = client.post(f"/workspaces/{alice.personal.id}/commitments/{manual.id}/transitions", headers=alice.headers,
                    json={"to_status": "completed", "expected_status": "confirmed"})
    assert r.status_code == 200
    return session.execute(text("SELECT id FROM review_decisions")).scalar_one()


def test_version_may_reference_a_decision_in_its_own_workspace(session, alice, manual, alice_decision):
    run(session, VERSION, ws=alice.personal.id, c=manual.id, actor=human_actor(session, alice.user.id).id,
        d=alice_decision)
    session.rollback()


def test_version_cannot_reference_a_decision_in_another_workspace(session, client, alice, bob, alice_decision):
    r = client.post(f"/workspaces/{bob.personal.id}/commitments", headers=bob.headers, json={"title": "Bob's"})
    rejects(session, VERSION, "commitment_versions_review_decision_fkey", IntegrityError,
            ws=bob.personal.id, c=r.json()["id"], actor=human_actor(session, bob.user.id).id, d=alice_decision)
    # Same user, other workspace: also refused.
    r = client.post(f"/workspaces/{alice.professional.id}/commitments", headers=alice.headers, json={"title": "Pro"})
    rejects(session, VERSION, "commitment_versions_review_decision_fkey", IntegrityError,
            ws=alice.professional.id, c=r.json()["id"], actor=human_actor(session, alice.user.id).id,
            d=alice_decision)


def test_version_without_a_decision_stays_valid(session, alice, manual):
    run(session, VERSION, ws=alice.personal.id, c=manual.id, actor=human_actor(session, alice.user.id).id, d=None)
    session.rollback()
