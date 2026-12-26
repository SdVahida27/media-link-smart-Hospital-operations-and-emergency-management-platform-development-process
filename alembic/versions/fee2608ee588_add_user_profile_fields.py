"""add user profile fields

Revision ID: fee2608ee588
Revises: 37e8dbbccef9
Create Date: 2026-07-30 16:16:48.935065

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'fee2608ee588'
down_revision: Union[str, None] = '37e8dbbccef9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("first_name", sa.String(length=100), nullable=True)
    )

    op.add_column(
        "users",
        sa.Column("last_name", sa.String(length=100), nullable=True)
    )

    op.add_column(
        "users",
        sa.Column("phone", sa.String(length=20), nullable=True)
    )

def downgrade() -> None:
    op.drop_column("users", "phone")
    op.drop_column("users", "last_name")
    op.drop_column("users", "first_name")