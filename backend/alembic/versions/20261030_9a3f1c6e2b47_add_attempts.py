# backend/alembic/versions/20261030_9a3f1c6e2b47_add_attempts.py
"""add attempts

Revision ID: 9a3f1c6e2b47
Revises: 7d4a9e2b6c18
Create Date: 2026-10-30 09:00:00.000000
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9a3f1c6e2b47'
down_revision: str | None = '7d4a9e2b6c18'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('attempts',
    sa.Column('collection_id', sa.Uuid(), nullable=False),
    sa.Column('owner_id', sa.Uuid(), nullable=False),
    sa.Column('question_id', sa.Uuid(), nullable=False),
    sa.Column('selected_index', sa.Integer(), nullable=True),
    sa.Column('response_text', sa.Text(), nullable=True),
    sa.Column('is_correct', sa.Boolean(), nullable=False),
    sa.Column('score', sa.Float(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('score >= 0 AND score <= 1', name=op.f('ck_attempts_score_range')),
    sa.ForeignKeyConstraint(['collection_id', 'owner_id'], ['collections.id', 'collections.owner_id'], name='fk_attempts_collection_owner', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['question_id'], ['questions.id'], name=op.f('fk_attempts_question_id_questions'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_attempts'))
    )
    op.create_index('ix_attempts_owner_id_collection_id', 'attempts', ['owner_id', 'collection_id'], unique=False)
    op.create_index('ix_attempts_question_id', 'attempts', ['question_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_attempts_question_id', table_name='attempts')
    op.drop_index('ix_attempts_owner_id_collection_id', table_name='attempts')
    op.drop_table('attempts')
