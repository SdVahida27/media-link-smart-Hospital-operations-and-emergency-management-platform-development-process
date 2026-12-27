
"""add medication administrations table

Revision ID: 58abb17ba135
Revises: ccf567a60167
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "58abb17ba135"
down_revision: Union[str, None] = "ccf567a60167"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "medication_administrations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("prescription_id", sa.Integer(), nullable=False),
        sa.Column("dispensing_id", sa.Integer(), nullable=False),
        sa.Column("admission_id", sa.Integer(), nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column("medicine_id", sa.Integer(), nullable=False),
        sa.Column("nurse_id", sa.Integer(), nullable=False),
        sa.Column("hospital_id", sa.Integer(), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("administered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dose", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('GIVEN', 'NOT_GIVEN', 'REFUSED', 'HELD')",
            name="ck_medication_administrations_status_valid",
        ),
        sa.CheckConstraint(
            "length(trim(dose)) > 0",
            name="ck_medication_administrations_dose_not_empty",
        ),
        sa.CheckConstraint(
            """
            (
                status = 'GIVEN'
                AND administered_at IS NOT NULL
            )
            OR
            (
                status IN ('NOT_GIVEN', 'REFUSED', 'HELD')
                AND administered_at IS NULL
                AND reason IS NOT NULL
                AND length(trim(reason)) > 0
            )
            """,
            name="ck_medication_administrations_status_details",
        ),
        sa.ForeignKeyConstraint(
            ["prescription_id"], ["prescriptions.id"]
        ),
        sa.ForeignKeyConstraint(
            ["dispensing_id"], ["medicine_dispensings.id"]
        ),
        sa.ForeignKeyConstraint(
            ["admission_id"], ["admissions.id"]
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"], ["users.id"]
        ),
        sa.ForeignKeyConstraint(
            ["medicine_id"], ["medicines.id"]
        ),
        sa.ForeignKeyConstraint(
            ["nurse_id"], ["nurses.id"]
        ),
        sa.ForeignKeyConstraint(
            ["hospital_id"], ["hospitals.id"]
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_medication_administrations_id",
        "medication_administrations",
        ["id"],
    )
    op.create_index(
        "ix_medication_administrations_prescription_id",
        "medication_administrations",
        ["prescription_id"],
    )
    op.create_index(
        "ix_medication_administrations_dispensing_id",
        "medication_administrations",
        ["dispensing_id"],
    )
    op.create_index(
        "ix_medication_administrations_admission_id",
        "medication_administrations",
        ["admission_id"],
    )
    op.create_index(
        "ix_medication_administrations_patient_id",
        "medication_administrations",
        ["patient_id"],
    )
    op.create_index(
        "ix_medication_administrations_medicine_id",
        "medication_administrations",
        ["medicine_id"],
    )
    op.create_index(
        "ix_medication_administrations_nurse_id",
        "medication_administrations",
        ["nurse_id"],
    )
    op.create_index(
        "ix_medication_administrations_hospital_id",
        "medication_administrations",
        ["hospital_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_medication_administrations_hospital_id",
        table_name="medication_administrations",
    )
    op.drop_index(
        "ix_medication_administrations_nurse_id",
        table_name="medication_administrations",
    )
    op.drop_index(
        "ix_medication_administrations_medicine_id",
        table_name="medication_administrations",
    )
    op.drop_index(
        "ix_medication_administrations_patient_id",
        table_name="medication_administrations",
    )
    op.drop_index(
        "ix_medication_administrations_admission_id",
        table_name="medication_administrations",
    )
    op.drop_index(
        "ix_medication_administrations_dispensing_id",
        table_name="medication_administrations",
    )
    op.drop_index(
        "ix_medication_administrations_prescription_id",
        table_name="medication_administrations",
    )
    op.drop_index(
        "ix_medication_administrations_id",
        table_name="medication_administrations",
    )
    op.drop_table("medication_administrations")
