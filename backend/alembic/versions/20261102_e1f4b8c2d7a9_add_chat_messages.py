# backend/alembic/versions/20261102_e1f4b8c2d7a9_add_chat_messages.py
"""add chat messages

Revision ID: e1f4b8c2d7a9
Revises: c7eb231407d3
Create Date: 2026-11-02 09:00:00.000000
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e1f4b8c2d7a9'
down_revision: str | None = 'c7eb231407d3'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('chat_messages',
    sa.Column('collection_id', sa.Uuid(), nullable=False),
    sa.Column('owner_id', sa.Uuid(), nullable=False),
    sa.Column('document_id', sa.Uuid(), nullable=False),
    sa.Column('topic_id', sa.Uuid(), nullable=True),
    sa.Column('role', sa.String(length=16), nullable=False),
    sa.Column('content', sa.Text(), nullable=False),
    sa.Column('status', sa.String(length=32), nullable=True),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('top_score', sa.Float(), nullable=True),
    sa.Column('sources', sa.JSON(), nullable=True),
    sa.Column('verification', sa.JSON(), nullable=True),
    sa.Column('model_name', sa.String(length=100), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("role IN ('user', 'assistant')", name=op.f('ck_chat_messages_role_valid')),
    sa.ForeignKeyConstraint(['collection_id', 'owner_id'], ['collections.id', 'collections.owner_id'], name='fk_chat_messages_collection_owner', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['document_id'], ['documents.id'], name=op.f('fk_chat_messages_document_id_documents'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['topic_id'], ['topics.id'], name=op.f('fk_chat_messages_topic_id_topics'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_chat_messages'))
    )
    op.create_index('ix_chat_messages_document_id_created_at', 'chat_messages', ['document_id', 'created_at'], unique=False)
    op.create_index('ix_chat_messages_owner_id', 'chat_messages', ['owner_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_chat_messages_owner_id', table_name='chat_messages')
    op.drop_index('ix_chat_messages_document_id_created_at', table_name='chat_messages')
    op.drop_table('chat_messages')
