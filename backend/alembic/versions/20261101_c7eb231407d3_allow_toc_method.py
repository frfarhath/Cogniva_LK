"""allow toc method

Revision ID: c7eb231407d3
Revises: 9a3f1c6e2b47
Create Date: 2026-11-01 19:23:18.365427
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c7eb231407d3'
down_revision: str | None = '9a3f1c6e2b47'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint(
        op.f("ck_document_sections_method_valid"),
        "document_sections",
        type_="check",
    )
    op.create_check_constraint(
        op.f("ck_document_sections_method_valid"),
        "document_sections",
        "method IN ('outline', 'heading', 'toc')",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_document_sections_method_valid"),
        "document_sections",
        type_="check",
    )
    op.create_check_constraint(
        op.f("ck_document_sections_method_valid"),
        "document_sections",
        "method IN ('outline', 'heading')",
    )