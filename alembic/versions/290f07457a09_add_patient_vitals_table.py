"""add patient vitals table

Revision ID: 290f07457a09
Revises: 026c28cd33fc
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "290f07457a09"
down_revision: Union[str, None] = "026c28cd33fc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "patient_vitals",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column("nurse_id", sa.Integer(), nullable=False),
        sa.Column("hospital_id", sa.Integer(), nullable=False),
        sa.Column("systolic_bp", sa.Integer(), nullable=False),
        sa.Column("diastolic_bp", sa.Integer(), nullable=False),
        sa.Column("pulse_rate", sa.Integer(), nullable=False),
        sa.Column("temperature", sa.Float(), nullable=False),
        sa.Column("spo2", sa.Integer(), nullable=False),
        sa.Column("respiratory_rate", sa.Integer(), nullable=False),
        sa.Column("height_cm", sa.Float(), nullable=True),
        sa.Column("weight_kg", sa.Float(), nullable=True),
        sa.Column("notes", sa.String(length=1000), nullable=True),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "systolic_bp BETWEEN 40 AND 300",
            name="ck_vitals_systolic_bp_range",
        ),
        sa.CheckConstraint(
            "diastolic_bp BETWEEN 20 AND 200",
            name="ck_vitals_diastolic_bp_range",
        ),
        sa.CheckConstraint(
            "systolic_bp > diastolic_bp",
            name="ck_vitals_systolic_gt_diastolic",
        ),
        sa.CheckConstraint(
            "pulse_rate BETWEEN 20 AND 250",
            name="ck_vitals_pulse_rate_range",
        ),
        sa.CheckConstraint(
            "temperature BETWEEN 25 AND 45",
            name="ck_vitals_temperature_range",
        ),
        sa.CheckConstraint(
            "spo2 BETWEEN 0 AND 100",
            name="ck_vitals_spo2_range",
        ),
        sa.CheckConstraint(
            "respiratory_rate BETWEEN 4 AND 60",
            name="ck_vitals_respiratory_rate_range",
        ),
        sa.CheckConstraint(
            "height_cm IS NULL OR height_cm BETWEEN 30 AND 250",
            name="ck_vitals_height_range",
        ),
        sa.CheckConstraint(
            "weight_kg IS NULL OR weight_kg BETWEEN 0.5 AND 500",
            name="ck_vitals_weight_range",
        ),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
        sa.ForeignKeyConstraint(["nurse_id"], ["nurses.id"]),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index("ix_patient_vitals_id", "patient_vitals", ["id"])
    op.create_index("ix_patient_vitals_patient_id", "patient_vitals", ["patient_id"])
    op.create_index("ix_patient_vitals_nurse_id", "patient_vitals", ["nurse_id"])
    op.create_index("ix_patient_vitals_hospital_id", "patient_vitals", ["hospital_id"])


def downgrade() -> None:
    op.drop_index("ix_patient_vitals_hospital_id", table_name="patient_vitals")
    op.drop_index("ix_patient_vitals_nurse_id", table_name="patient_vitals")
    op.drop_index("ix_patient_vitals_patient_id", table_name="patient_vitals")
    op.drop_index("ix_patient_vitals_id", table_name="patient_vitals")
    op.drop_table("patient_vitals")
