
"""add reset token jti to users

Revision ID: 3dfdaa7450c7
Revises: f9fbcb382c7a
Create Date: 2026-12-26 22:32:43.210011
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers
revision: str = '3dfdaa7450c7'
down_revision: Union[str, None] = 'f9fbcb382c7a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'users',
        sa.Column(
            'reset_token_jti',
            sa.String(length=36),
            nullable=True
        )
    )


def downgrade() -> None:
    op.drop_column('users', 'reset_token_jti')
