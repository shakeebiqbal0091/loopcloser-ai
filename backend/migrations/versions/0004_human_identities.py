"""human identities (M2 authentication, ADR-027).

Adds external sign-in identities (issuer + subject, never email) linked to a
User, and a reversible account-disabled marker on users. Existing rows are not
changed: existing Users simply have no identity until the owner links one.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-18 00:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0004'
down_revision: Union[str, None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('disabled_at', sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        'user_identities',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('issuer', sa.String(length=500), nullable=False),
        sa.Column('subject', sa.String(length=255), nullable=False),
        sa.Column('linked_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('unlinked_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("issuer <> '' AND subject <> ''", name='identity_not_blank'),
        sa.CheckConstraint('unlinked_at IS NULL OR unlinked_at >= linked_at',
                           name='identity_unlinked_after_linked'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('issuer', 'subject', name='identity_issuer_subject'),
    )
    op.create_index('one_active_identity_per_user', 'user_identities', ['user_id'], unique=True,
                    postgresql_where=sa.text('unlinked_at IS NULL'))

    # Identity rows are never deleted or rewritten; the only allowed change is
    # unlinking once (ADR-027 #4).
    op.execute("""
        CREATE FUNCTION loopcloser_identity_guard() RETURNS trigger AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'user_identities rows are never deleted; unlink instead';
            END IF;
            IF NEW.id <> OLD.id OR NEW.user_id <> OLD.user_id OR NEW.issuer <> OLD.issuer
               OR NEW.subject <> OLD.subject OR NEW.linked_at <> OLD.linked_at
               OR OLD.unlinked_at IS NOT NULL THEN
                RAISE EXCEPTION 'user_identities: the only allowed change is unlinking once';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
    """)
    op.execute("CREATE TRIGGER user_identities_guard BEFORE UPDATE OR DELETE ON user_identities "
               "FOR EACH ROW EXECUTE FUNCTION loopcloser_identity_guard()")


def downgrade() -> None:
    # Stop, rather than silently discard sign-in links or disabled accounts.
    bind = op.get_bind()
    identities = bind.execute(sa.text("SELECT count(*) FROM user_identities")).scalar_one()
    disabled = bind.execute(sa.text("SELECT count(*) FROM users WHERE disabled_at IS NOT NULL")).scalar_one()
    if identities or disabled:
        raise RuntimeError(f"Refusing to downgrade: {identities} linked identities and {disabled} "
                           "disabled accounts would be lost. Back up and remove them deliberately first.")
    op.execute("DROP TRIGGER user_identities_guard ON user_identities")
    op.execute("DROP FUNCTION loopcloser_identity_guard()")
    op.drop_index('one_active_identity_per_user', table_name='user_identities')
    op.drop_table('user_identities')
    op.drop_column('users', 'disabled_at')
