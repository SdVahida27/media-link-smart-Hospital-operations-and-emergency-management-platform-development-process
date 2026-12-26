from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "039393d302bb"
down_revision: Union[str, None] = "3f204915799b"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "medical_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("appointment_id", sa.Integer(), nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column("doctor_id", sa.Integer(), nullable=False),
        sa.Column("symptoms", sa.Text(), nullable=False),
        sa.Column("diagnosis", sa.Text(), nullable=False),
        sa.Column("treatment", sa.Text(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),

        sa.ForeignKeyConstraint(
            ["appointment_id"],
            ["appointments.id"]
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["users.id"]
        ),
        sa.ForeignKeyConstraint(
            ["doctor_id"],
            ["doctors.id"]
        ),
    )


def downgrade() -> None:
    op.drop_table("medical_records")