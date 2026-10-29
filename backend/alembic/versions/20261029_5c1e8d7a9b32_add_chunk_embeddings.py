# backend/alembic/versions/20261029_5c1e8d7a9b32_add_chunk_embeddings.py
"""add chunk embeddings

Revision ID: 5c1e8d7a9b32
Revises: 3b7f2a9c5d10
Create Date: 2026-10-29 09:00:00.000000
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5c1e8d7a9b32'
down_revision: str | None = '3b7f2a9c5d10'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('chunk_embeddings',
    sa.Column('chunk_id', sa.Uuid(), nullable=False),
    sa.Column('model_name', sa.String(length=200), nullable=False),
    sa.Column('dimension', sa.Integer(), nullable=False),
    sa.Column('vector', sa.LargeBinary(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('dimension > 0', name=op.f('ck_chunk_embeddings_dimension_positive')),
    sa.CheckConstraint('length(vector) = dimension * 4', name=op.f('ck_chunk_embeddings_vector_size_matches')),
    sa.ForeignKeyConstraint(['chunk_id'], ['chunks.id'], name=op.f('fk_chunk_embeddings_chunk_id_chunks'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('chunk_id', name=op.f('pk_chunk_embeddings'))
    )
    op.create_index('ix_chunk_embeddings_model_name', 'chunk_embeddings', ['model_name'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_chunk_embeddings_model_name', table_name='chunk_embeddings')
    op.drop_table('chunk_embeddings')