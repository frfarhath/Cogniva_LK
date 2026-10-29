# backend/alembic/versions/20261029_7d4a9e2b6c18_add_questions.py
"""add questions

Revision ID: 7d4a9e2b6c18
Revises: 5c1e8d7a9b32
Create Date: 2026-10-29 12:00:00.000000
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7d4a9e2b6c18'
down_revision: str | None = '5c1e8d7a9b32'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('questions',
    sa.Column('collection_id', sa.Uuid(), nullable=False),
    sa.Column('owner_id', sa.Uuid(), nullable=False),
    sa.Column('document_id', sa.Uuid(), nullable=False),
    sa.Column('chunk_id', sa.Uuid(), nullable=True),
    sa.Column('topic_id', sa.Uuid(), nullable=True),
    sa.Column('page_number', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('question_text', sa.Text(), nullable=False),
    sa.Column('options', sa.JSON(), nullable=True),
    sa.Column('correct_index', sa.Integer(), nullable=True),
    sa.Column('answer_text', sa.Text(), nullable=False),
    sa.Column('explanation', sa.Text(), nullable=False),
    sa.Column('source_excerpt', sa.Text(), nullable=False),
    sa.Column('fingerprint', sa.String(length=64), nullable=False),
    sa.Column('model_name', sa.String(length=100), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("kind IN ('mcq', 'short_answer')", name=op.f('ck_questions_kind_valid')),
    sa.CheckConstraint('page_number >= 1', name=op.f('ck_questions_page_number_positive')),
    sa.CheckConstraint("kind <> 'mcq' OR (correct_index IS NOT NULL AND correct_index BETWEEN 0 AND 3)", name=op.f('ck_questions_mcq_correct_index_valid')),
    sa.ForeignKeyConstraint(['chunk_id'], ['chunks.id'], name=op.f('fk_questions_chunk_id_chunks'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['collection_id', 'owner_id'], ['collections.id', 'collections.owner_id'], name='fk_questions_collection_owner', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['document_id'], ['documents.id'], name=op.f('fk_questions_document_id_documents'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['topic_id'], ['topics.id'], name=op.f('fk_questions_topic_id_topics'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_questions')),
    sa.UniqueConstraint('collection_id', 'fingerprint', name='uq_questions_collection_fingerprint')
    )
    op.create_index('ix_questions_chunk_id', 'questions', ['chunk_id'], unique=False)
    op.create_index('ix_questions_collection_id_kind', 'questions', ['collection_id', 'kind'], unique=False)
    op.create_index('ix_questions_document_id', 'questions', ['document_id'], unique=False)
    op.create_index('ix_questions_owner_id', 'questions', ['owner_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_questions_owner_id', table_name='questions')
    op.drop_index('ix_questions_document_id', table_name='questions')
    op.drop_index('ix_questions_collection_id_kind', table_name='questions')
    op.drop_index('ix_questions_chunk_id', table_name='questions')
    op.drop_table('questions')