"""allow practice question kind

Revision ID: a2c4e6f81b35
Revises: e1f4b8c2d7a9
Create Date: 2026-11-10 09:00:00.000000
"""
from collections.abc import Sequence

from alembic import op

revision: str = 'a2c4e6f81b35'
down_revision: str | None = 'e1f4b8c2d7a9'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint(op.f("ck_questions_kind_valid"), "questions", type_="check")
    op.create_check_constraint(
        op.f("ck_questions_kind_valid"),
        "questions",
        "kind IN ('mcq', 'short_answer', 'practice')",
    )


def downgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM questions
                WHERE kind = 'practice'
            ) THEN
                RAISE EXCEPTION
                    'Cannot downgrade: practice questions exist. '
                    'Remove or migrate them explicitly first.';
            END IF;
        END $$;
    """)

    op.drop_constraint(
        op.f("ck_questions_kind_valid"),
        "questions",
        type_="check",
    )

    op.create_check_constraint(
        op.f("ck_questions_kind_valid"),
        "questions",
        "kind IN ('mcq', 'short_answer')",
    ) 
