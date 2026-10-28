# backend/alembic/versions/20261028_3b7f2a9c5d10_add_topics.py
"""add topics

Revision ID: 3b7f2a9c5d10
Revises: 104c9eb08249
Create Date: 2026-10-28 09:00:00.000000
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3b7f2a9c5d10'
down_revision: str | None = '104c9eb08249'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('document_sections',
    sa.Column('document_id', sa.Uuid(), nullable=False),
    sa.Column('ordinal', sa.Integer(), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('normalized_title', sa.String(length=200), nullable=False),
    sa.Column('level', sa.Integer(), nullable=False),
    sa.Column('start_page', sa.Integer(), nullable=False),
    sa.Column('end_page', sa.Integer(), nullable=False),
    sa.Column('method', sa.String(length=16), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('ordinal >= 0', name=op.f('ck_document_sections_ordinal_non_negative')),
    sa.CheckConstraint('level >= 1', name=op.f('ck_document_sections_level_positive')),
    sa.CheckConstraint('start_page >= 1 AND end_page >= start_page', name=op.f('ck_document_sections_page_range_valid')),
    sa.CheckConstraint("method IN ('outline', 'heading')", name=op.f('ck_document_sections_method_valid')),
    sa.ForeignKeyConstraint(['document_id'], ['documents.id'], name=op.f('fk_document_sections_document_id_documents'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_document_sections')),
    sa.UniqueConstraint('document_id', 'ordinal', name='uq_document_sections_document_ordinal')
    )
    op.create_index('ix_document_sections_normalized_title', 'document_sections', ['normalized_title'], unique=False)
    op.create_table('topics',
    sa.Column('collection_id', sa.Uuid(), nullable=False),
    sa.Column('owner_id', sa.Uuid(), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('normalized_name', sa.String(length=200), nullable=False),
    sa.Column('is_user_edited', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['collection_id', 'owner_id'], ['collections.id', 'collections.owner_id'], name='fk_topics_collection_owner', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_topics')),
    sa.UniqueConstraint('collection_id', 'normalized_name', name='uq_topics_collection_normalized_name'),
    sa.UniqueConstraint('id', 'collection_id', name='uq_topics_id_collection_id')
    )
    op.create_index('ix_topics_owner_id', 'topics', ['owner_id'], unique=False)
    op.create_table('topic_aliases',
    sa.Column('topic_id', sa.Uuid(), nullable=False),
    sa.Column('collection_id', sa.Uuid(), nullable=False),
    sa.Column('normalized_alias', sa.String(length=200), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['topic_id', 'collection_id'], ['topics.id', 'topics.collection_id'], name='fk_topic_aliases_topic_collection', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_topic_aliases')),
    sa.UniqueConstraint('collection_id', 'normalized_alias', name='uq_topic_aliases_collection_alias')
    )
    op.create_index('ix_topic_aliases_topic_id', 'topic_aliases', ['topic_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_topic_aliases_topic_id', table_name='topic_aliases')
    op.drop_table('topic_aliases')
    op.drop_index('ix_topics_owner_id', table_name='topics')
    op.drop_table('topics')
    op.drop_index('ix_document_sections_normalized_title', table_name='document_sections')
    op.drop_table('document_sections')