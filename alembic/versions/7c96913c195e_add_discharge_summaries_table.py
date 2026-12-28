"""add discharge summaries table

Revision ID: 7c96913c195e
Revises: 58abb17ba135
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7c96913c195e"
down_revision: Union[str, None] = "58abb17ba135"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "discharge_summaries",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("admission_id", sa.Integer(), nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column("doctor_id", sa.Integer(), nullable=False),
        sa.Column("hospital_id", sa.Integer(), nullable=False),
        sa.Column("final_diagnosis", sa.Text(), nullable=False),
        sa.Column("treatment_summary", sa.Text(), nullable=False),
        sa.Column("discharge_medications", sa.Text(), nullable=True),
        sa.Column("condition_at_discharge", sa.String(length=100), nullable=False),
        sa.Column("follow_up_instructions", sa.Text(), nullable=False),
        sa.Column("discharge_date", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["admission_id"], ["admissions.id"]),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"]),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"]),
        sa.ForeignKeyConstraint(["patient_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "admission_id",
            name="uq_discharge_summary_admission",
        ),
    )

    op.create_index(
        "ix_discharge_summaries_admission_id",
        "discharge_summaries",
        ["admission_id"],
    )
    op.create_index(
        "ix_discharge_summaries_doctor_id",
        "discharge_summaries",
        ["doctor_id"],
    )
    op.create_index(
        "ix_discharge_summaries_hospital_id",
        "discharge_summaries",
        ["hospital_id"],
    )
    op.create_index(
        "ix_discharge_summaries_id",
        "discharge_summaries",
        ["id"],
    )
    op.create_index(
        "ix_discharge_summaries_patient_id",
        "discharge_summaries",
        ["patient_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_discharge_summaries_patient_id",
        table_name="discharge_summaries",
    )
    op.drop_index(
        "ix_discharge_summaries_id",
        table_name="discharge_summaries",
    )
    op.drop_index(
        "ix_discharge_summaries_hospital_id",
        table_name="discharge_summaries",
    )
    op.drop_index(
        "ix_discharge_summaries_doctor_id",
        table_name="discharge_summaries",
    )
    op.drop_index(
        "ix_discharge_summaries_admission_id",
        table_name="discharge_summaries",
    )
    op.drop_table("discharge_summaries")
