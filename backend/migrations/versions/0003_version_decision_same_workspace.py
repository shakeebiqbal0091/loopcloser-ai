"""version decision same workspace (M2b audit correction).

A Commitment Version may reference only a Review Decision in its own
workspace. Replaces the single-column foreign key from 0001 with a composite
(review_decision_id, workspace_id) foreign key. A null reference stays valid.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-17 00:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0003'
down_revision: Union[str, None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Stop, rather than delete or rewrite history, if any existing version
    # already references a decision from another workspace.
    offending = op.get_bind().execute(sa.text(
        "SELECT v.id, v.workspace_id, d.id AS decision_id, d.workspace_id AS decision_workspace_id "
        "FROM commitment_versions v JOIN review_decisions d ON d.id = v.review_decision_id "
        "WHERE d.workspace_id <> v.workspace_id ORDER BY v.id")).all()
    if offending:
        rows = "; ".join(f"version {r.id} (workspace {r.workspace_id}) -> decision {r.decision_id} "
                         f"(workspace {r.decision_workspace_id})" for r in offending)
        raise RuntimeError(f"Refusing to upgrade: commitment versions reference review decisions "
                           f"in another workspace: {rows}")

    op.create_unique_constraint('review_decision_id_workspace', 'review_decisions', ['id', 'workspace_id'])
    op.drop_constraint('commitment_versions_review_decision_id_fkey', 'commitment_versions', type_='foreignkey')
    op.create_foreign_key('commitment_versions_review_decision_fkey', 'commitment_versions', 'review_decisions',
                          ['review_decision_id', 'workspace_id'], ['id', 'workspace_id'])


def downgrade() -> None:
    # Restores the 0001 single-column reference. No data is changed.
    op.drop_constraint('commitment_versions_review_decision_fkey', 'commitment_versions', type_='foreignkey')
    op.create_foreign_key('commitment_versions_review_decision_id_fkey', 'commitment_versions',
                          'review_decisions', ['review_decision_id'], ['id'])
    op.drop_constraint('review_decision_id_workspace', 'review_decisions', type_='unique')
