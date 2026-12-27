
"""add nurse database constraints

Revision ID: 026c28cd33fc
Revises: 3dfdaa7450c7
Create Date: 2026-12-27 11:05:21.080712
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "026c28cd33fc"
down_revision: Union[str, None] = "3dfdaa7450c7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "nurses",
        "is_active",
        existing_type=sa.Boolean(),
        nullable=False,
    )

    op.create_check_constraint(
        "ck_nurses_experience_range",
        "nurses",
        "experience >= 0 AND experience <= 60",
    )

    op.create_check_constraint(
        "ck_nurses_qualification_not_empty",
        "nurses",
        "length(trim(qualification)) > 0",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_nurses_qualification_not_empty",
        "nurses",
        type_="check",
    )

    op.drop_constraint(
        "ck_nurses_experience_range",
        "nurses",
        type_="check",
    )

    op.alter_column(
        "nurses",
        "is_active",
        existing_type=sa.Boolean(),
        nullable=True,
    )
