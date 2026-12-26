
"""add unique queue token constraint

Revision ID: 36db8d2b89a6
Revises: 244370cb64c9
Create Date: 2026-12-06 17:36:57.249397
"""
from typing import Sequence, Union

from alembic import op

revision: str = '36db8d2b89a6'
down_revision: Union[str, None] = '244370cb64c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint(
        'uq_queue_doctor_date_token',
        'queues',
        ['doctor_id', 'queue_date', 'token_number']
    )


def downgrade() -> None:
    op.drop_constraint(
        'uq_queue_doctor_date_token',
        'queues',
        type_='unique'
    )
