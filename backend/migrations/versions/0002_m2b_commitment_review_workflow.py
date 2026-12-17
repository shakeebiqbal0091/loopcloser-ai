"""m2b commitment review workflow (ADR-025).

Adds minimal Gmail connection, Source Item and Worker Run provenance records
(local test records only; no credentials), Commitment Candidates, commitment
source links, candidate review subjects and the database guards for review
decisions.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-16 21:24:22.242201
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0002'
down_revision: Union[str, None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OUTCOMES = ("promote", "not_a_commitment", "confirm", "reject_or_cancel",
            "confirm_completion", "reject_insufficient_evidence", "defer")

REVIEW_DECISION_GUARD = """
CREATE FUNCTION loopcloser_review_decision_guard() RETURNS trigger AS $$
DECLARE
    item review_items%ROWTYPE;
    decider actors%ROWTYPE;
    current_decision uuid;
    allowed text[];
BEGIN
    SELECT * INTO item FROM review_items
     WHERE id = NEW.review_item_id AND workspace_id = NEW.workspace_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'review item not found in this workspace';
    END IF;
    -- Only a human Actor, deciding as the User it represents (DOMAIN_MODEL 4.5).
    SELECT * INTO decider FROM actors WHERE id = NEW.actor_id;
    IF decider.kind IS DISTINCT FROM 'human' OR decider.user_id IS DISTINCT FROM NEW.decided_by_user_id THEN
        RAISE EXCEPTION 'review decisions are made only by the human user they name';
    END IF;
    allowed := CASE item.review_type
        WHEN 'candidate_review' THEN ARRAY['promote', 'not_a_commitment', 'defer']
        WHEN 'commitment_review' THEN ARRAY['confirm', 'reject_or_cancel', 'defer']
        WHEN 'completion_confirmation' THEN ARRAY['confirm_completion', 'reject_insufficient_evidence', 'defer']
        ELSE ARRAY[]::text[] END;
    IF NOT (NEW.outcome = ANY (allowed)) THEN
        RAISE EXCEPTION 'outcome % is not permitted for a % review', NEW.outcome, item.review_type;
    END IF;
    -- No reconsideration of resolved reviews in M2b.
    IF NOT item.is_open THEN
        RAISE EXCEPTION 'review item % is already resolved', item.id;
    END IF;
    -- Decisions form one chain: each new decision supersedes the current one.
    SELECT d.id INTO current_decision FROM review_decisions d
     WHERE d.review_item_id = item.id
       AND NOT EXISTS (SELECT 1 FROM review_decisions s WHERE s.supersedes_decision_id = d.id);
    IF NEW.supersedes_decision_id IS DISTINCT FROM current_decision THEN
        RAISE EXCEPTION 'a new decision must supersede the current decision of its review item';
    END IF;
    PERFORM set_config('loopcloser.review_guard', 'on', true);
    UPDATE review_items SET is_open = (NEW.outcome = 'defer') WHERE id = item.id;
    PERFORM set_config('loopcloser.review_guard', 'off', true);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

REVIEW_ITEM_GUARD = """
CREATE FUNCTION loopcloser_review_item_guard() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'review_items cannot be deleted';
    END IF;
    IF (to_jsonb(NEW) - 'is_open') IS DISTINCT FROM (to_jsonb(OLD) - 'is_open') THEN
        RAISE EXCEPTION 'a review item''s type, subject and workspace cannot change';
    END IF;
    IF NEW.is_open IS DISTINCT FROM OLD.is_open
       AND current_setting('loopcloser.review_guard', true) IS DISTINCT FROM 'on' THEN
        RAISE EXCEPTION 'a review item opens or closes only through a review decision';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

CANDIDATE_GUARD = """
CREATE FUNCTION loopcloser_candidate_guard() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'commitment_candidates cannot be deleted';
    END IF;
    -- The only permitted change: recording the one promotion.
    IF OLD.promoted_commitment_id IS NOT NULL OR NEW.promoted_commitment_id IS NULL
       OR (to_jsonb(NEW) - 'promoted_commitment_id') IS DISTINCT FROM (to_jsonb(OLD) - 'promoted_commitment_id') THEN
        RAISE EXCEPTION 'a candidate is never edited; it can be promoted only once';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""


def upgrade() -> None:
    op.create_table('gmail_connections',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('workspace_id', sa.UUID(), nullable=False),
    sa.Column('account_label', sa.String(length=320), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('id', 'workspace_id', name='gmail_connection_id_workspace')
    )
    op.create_index(op.f('ix_gmail_connections_workspace_id'), 'gmail_connections', ['workspace_id'], unique=False)
    op.create_table('worker_runs',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('workspace_id', sa.UUID(), nullable=False),
    sa.Column('capability', sa.String(length=40), nullable=False),
    sa.Column('trigger', sa.String(length=40), nullable=False),
    sa.Column('model_version', sa.String(length=100), nullable=True),
    sa.Column('prompt_version', sa.String(length=100), nullable=True),
    sa.Column('outcome', sa.String(length=30), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("capability IN ('commitment_capture', 'commitment_monitoring', 'followup_preparation', 'completion_verification')", name='worker_run_capability'),
    sa.CheckConstraint("outcome IN ('running', 'succeeded', 'failed', 'interrupted', 'partially_completed')", name='worker_run_outcome'),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('id', 'workspace_id', name='worker_run_id_workspace')
    )
    op.create_index(op.f('ix_worker_runs_workspace_id'), 'worker_runs', ['workspace_id'], unique=False)
    op.create_table('source_items',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('workspace_id', sa.UUID(), nullable=False),
    sa.Column('connection_id', sa.UUID(), nullable=False),
    sa.Column('provider', sa.String(length=20), nullable=False),
    sa.Column('provider_message_id', sa.String(length=500), nullable=False),
    sa.Column('source_timestamp', sa.DateTime(timezone=True), nullable=True),
    sa.Column('availability', sa.String(length=20), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("availability IN ('available', 'unavailable')", name='source_item_availability'),
    sa.CheckConstraint("provider IN ('gmail')", name='source_item_provider'),
    sa.ForeignKeyConstraint(['connection_id', 'workspace_id'], ['gmail_connections.id', 'gmail_connections.workspace_id'], ),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('connection_id', 'provider_message_id', name='source_item_provider_id'),
    sa.UniqueConstraint('id', 'workspace_id', name='source_item_id_workspace')
    )
    op.create_index(op.f('ix_source_items_workspace_id'), 'source_items', ['workspace_id'], unique=False)
    op.create_table('commitment_candidates',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('workspace_id', sa.UUID(), nullable=False),
    sa.Column('source_item_id', sa.UUID(), nullable=False),
    sa.Column('worker_run_id', sa.UUID(), nullable=False),
    sa.Column('title', sa.String(length=300), nullable=True),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('priority', sa.String(length=10), nullable=False),
    sa.Column('deadline_kind', sa.String(length=10), nullable=False),
    sa.Column('deadline_date', sa.Date(), nullable=True),
    sa.Column('deadline_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('deadline_timezone', sa.String(length=64), nullable=True),
    sa.Column('deadline_text', sa.String(length=300), nullable=True),
    sa.Column('deadline_basis', sa.String(length=20), nullable=False),
    sa.Column('extraction_confidence', sa.Double(), nullable=True),
    sa.Column('uncertainty', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('promoted_commitment_id', sa.UUID(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("(deadline_kind = 'none' AND deadline_date IS NULL AND deadline_at IS NULL) OR (deadline_kind = 'date' AND deadline_date IS NOT NULL AND deadline_at IS NULL) OR (deadline_kind = 'datetime' AND deadline_at IS NOT NULL AND deadline_date IS NULL     AND deadline_timezone IS NOT NULL)", name='candidate_deadline_shape'),
    sa.CheckConstraint("deadline_basis IN ('explicit', 'user_confirmed', 'inferred', 'absent')", name='candidate_deadline_basis'),
    sa.CheckConstraint("deadline_kind IN ('none', 'date', 'datetime')", name='candidate_deadline_kind'),
    sa.CheckConstraint("priority IN ('low', 'normal', 'high', 'urgent')", name='candidate_priority'),
    sa.CheckConstraint('extraction_confidence BETWEEN 0 AND 1', name='candidate_confidence_range'),
    sa.ForeignKeyConstraint(['promoted_commitment_id', 'workspace_id'], ['commitments.id', 'commitments.workspace_id'], ),
    sa.ForeignKeyConstraint(['source_item_id', 'workspace_id'], ['source_items.id', 'source_items.workspace_id'], ),
    sa.ForeignKeyConstraint(['worker_run_id', 'workspace_id'], ['worker_runs.id', 'worker_runs.workspace_id'], ),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('id', 'workspace_id', name='candidate_id_workspace'),
    sa.UniqueConstraint('promoted_commitment_id')
    )
    op.create_index(op.f('ix_commitment_candidates_workspace_id'), 'commitment_candidates', ['workspace_id'], unique=False)
    op.create_table('commitment_source_links',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('workspace_id', sa.UUID(), nullable=False),
    sa.Column('commitment_id', sa.UUID(), nullable=False),
    sa.Column('source_item_id', sa.UUID(), nullable=False),
    sa.Column('purpose', sa.String(length=20), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("purpose IN ('provenance', 'context')", name='source_link_purpose'),
    sa.ForeignKeyConstraint(['commitment_id', 'workspace_id'], ['commitments.id', 'commitments.workspace_id'], ),
    sa.ForeignKeyConstraint(['source_item_id', 'workspace_id'], ['source_items.id', 'source_items.workspace_id'], ),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('commitment_id', 'source_item_id', 'purpose', name='commitment_source_link_unique')
    )
    op.create_index(op.f('ix_commitment_source_links_workspace_id'), 'commitment_source_links', ['workspace_id'], unique=False)
    op.add_column('commitments', sa.Column('extraction_confidence', sa.Double(), nullable=True))
    op.add_column('commitments', sa.Column('worker_run_id', sa.UUID(), nullable=True))
    op.create_check_constraint('commitment_confidence_range', 'commitments',
                               'extraction_confidence BETWEEN 0 AND 1')
    op.create_foreign_key('commitments_worker_run_fkey', 'commitments', 'worker_runs',
                          ['worker_run_id', 'workspace_id'], ['id', 'workspace_id'])

    op.add_column('review_items', sa.Column('candidate_id', sa.UUID(), nullable=True))
    op.add_column('review_items', sa.Column('is_open', sa.Boolean(), server_default=sa.text('true'), nullable=False))
    op.alter_column('review_items', 'commitment_id', existing_type=sa.UUID(), nullable=True)
    op.create_foreign_key('review_items_candidate_fkey', 'review_items', 'commitment_candidates',
                          ['candidate_id', 'workspace_id'], ['id', 'workspace_id'])
    op.create_check_constraint(
        'review_subject_matches_type', 'review_items',
        "(review_type IN ('commitment_review', 'completion_confirmation')"
        "  AND commitment_id IS NOT NULL AND candidate_id IS NULL)"
        " OR (review_type = 'candidate_review'"
        "  AND candidate_id IS NOT NULL AND commitment_id IS NULL)")
    # M2a completion reviews are created and resolved in one action: close them.
    op.execute("UPDATE review_items SET is_open = false WHERE EXISTS "
               "(SELECT 1 FROM review_decisions d WHERE d.review_item_id = review_items.id)")
    # D2: every commitment already in needs_review gets its open review
    # (created by the System actor, since no review existed before M2b).
    op.execute("INSERT INTO review_items (id, workspace_id, review_type, commitment_id, "
               "created_by_actor_id, created_at, is_open) "
               "SELECT gen_random_uuid(), c.workspace_id, 'commitment_review', c.id, "
               "'00000000-0000-0000-0000-00000000a003', now(), true FROM commitments c "
               "WHERE c.status = 'needs_review'")
    op.create_index('one_open_commitment_review', 'review_items', ['commitment_id'], unique=True,
                    postgresql_where=sa.text("is_open AND review_type = 'commitment_review'"))
    op.create_index('one_candidate_review_per_candidate', 'review_items', ['candidate_id'], unique=True,
                    postgresql_where=sa.text("review_type = 'candidate_review'"))

    op.create_check_constraint('review_outcome', 'review_decisions',
                               "outcome IN (" + ", ".join(f"'{o}'" for o in OUTCOMES) + ")")

    op.execute(REVIEW_DECISION_GUARD)
    op.execute("CREATE TRIGGER review_decisions_guard BEFORE INSERT ON review_decisions "
               "FOR EACH ROW EXECUTE FUNCTION loopcloser_review_decision_guard()")
    op.execute(REVIEW_ITEM_GUARD)
    op.execute("CREATE TRIGGER review_items_guard BEFORE UPDATE OR DELETE ON review_items "
               "FOR EACH ROW EXECUTE FUNCTION loopcloser_review_item_guard()")
    op.execute(CANDIDATE_GUARD)
    op.execute("CREATE TRIGGER commitment_candidates_guard BEFORE UPDATE OR DELETE ON commitment_candidates "
               "FOR EACH ROW EXECUTE FUNCTION loopcloser_candidate_guard()")
    # Provenance links are history: append-only, like versions and audit events.
    op.execute("CREATE TRIGGER commitment_source_links_append_only BEFORE UPDATE OR DELETE "
               "ON commitment_source_links FOR EACH ROW EXECUTE FUNCTION loopcloser_reject_change()")


def downgrade() -> None:
    # Refuse rather than destroy M2b records (CLAUDE.md §12): downgrading is
    # only possible while no M2b data exists.
    bind = op.get_bind()
    for table in ("gmail_connections", "source_items", "worker_runs", "commitment_candidates",
                  "commitment_source_links"):
        if bind.execute(sa.text(f"SELECT EXISTS (SELECT 1 FROM {table})")).scalar():
            raise RuntimeError(f"Refusing to downgrade: {table} contains data.")
    if bind.execute(sa.text("SELECT EXISTS (SELECT 1 FROM review_items WHERE review_type <> 'completion_confirmation')"
                            " OR EXISTS (SELECT 1 FROM commitments WHERE worker_run_id IS NOT NULL)")).scalar():
        raise RuntimeError("Refusing to downgrade: M2b review or capture data exists.")

    op.execute("DROP TRIGGER commitment_source_links_append_only ON commitment_source_links")
    op.execute("DROP TRIGGER commitment_candidates_guard ON commitment_candidates")
    op.execute("DROP FUNCTION loopcloser_candidate_guard()")
    op.execute("DROP TRIGGER review_items_guard ON review_items")
    op.execute("DROP FUNCTION loopcloser_review_item_guard()")
    op.execute("DROP TRIGGER review_decisions_guard ON review_decisions")
    op.execute("DROP FUNCTION loopcloser_review_decision_guard()")
    op.drop_constraint('review_outcome', 'review_decisions', type_='check')

    op.drop_index('one_candidate_review_per_candidate', table_name='review_items')
    op.drop_index('one_open_commitment_review', table_name='review_items')
    op.drop_constraint('review_subject_matches_type', 'review_items', type_='check')
    op.drop_constraint('review_items_candidate_fkey', 'review_items', type_='foreignkey')
    op.alter_column('review_items', 'commitment_id', existing_type=sa.UUID(), nullable=False)
    op.drop_column('review_items', 'is_open')
    op.drop_column('review_items', 'candidate_id')

    op.drop_constraint('commitments_worker_run_fkey', 'commitments', type_='foreignkey')
    op.drop_constraint('commitment_confidence_range', 'commitments', type_='check')
    op.drop_column('commitments', 'worker_run_id')
    op.drop_column('commitments', 'extraction_confidence')

    op.drop_index(op.f('ix_commitment_source_links_workspace_id'), table_name='commitment_source_links')
    op.drop_table('commitment_source_links')
    op.drop_index(op.f('ix_commitment_candidates_workspace_id'), table_name='commitment_candidates')
    op.drop_table('commitment_candidates')
    op.drop_index(op.f('ix_source_items_workspace_id'), table_name='source_items')
    op.drop_table('source_items')
    op.drop_index(op.f('ix_worker_runs_workspace_id'), table_name='worker_runs')
    op.drop_table('worker_runs')
    op.drop_index(op.f('ix_gmail_connections_workspace_id'), table_name='gmail_connections')
    op.drop_table('gmail_connections')
