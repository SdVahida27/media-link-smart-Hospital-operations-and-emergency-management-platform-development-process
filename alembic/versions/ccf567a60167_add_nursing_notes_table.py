"""add nursing notes table

Revision ID: ccf567a60167
Revises: 290f07457a09
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "ccf567a60167"
down_revision: Union[str, None] = "290f07457a09"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    op.create_table(
        "nursing_notes",

        sa.Column("id", sa.Integer(), nullable=False),

        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column("nurse_id", sa.Integer(), nullable=False),
        sa.Column("hospital_id", sa.Integer(), nullable=False),

        sa.Column("note_type", sa.String(length=20), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),

        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),

        sa.CheckConstraint(
            "note_type IN ('OBSERVATION', 'CARE', 'PROGRESS', 'INCIDENT')",
            name="ck_nursing_notes_type_valid",
        ),

        sa.CheckConstraint(
            "length(trim(note)) > 0",
            name="ck_nursing_notes_note_not_empty",
        ),

        sa.ForeignKeyConstraint(
            ["patient_id"], ["patients.id"]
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
        "ix_nursing_notes_id",
        "nursing_notes",
        ["id"],
    )

    op.create_index(
        "ix_nursing_notes_patient_id",
        "nursing_notes",
        ["patient_id"],
    )

    op.create_index(
        "ix_nursing_notes_nurse_id",
        "nursing_notes",
        ["nurse_id"],
    )

    op.create_index(
        "ix_nursing_notes_hospital_id",
        "nursing_notes",
        ["hospital_id"],
    )


def downgrade() -> None:

    op.drop_index(
        "ix_nursing_notes_hospital_id",
        table_name="nursing_notes",
    )

    op.drop_index(
        "ix_nursing_notes_nurse_id",
        table_name="nursing_notes",
    )

    op.drop_index(
        "ix_nursing_notes_patient_id",
        table_name="nursing_notes",
    )

    op.drop_index(
        "ix_nursing_notes_id",
        table_name="nursing_notes",
    )

    op.drop_table("nursing_notes")