from typing import Union

from alembic import op


revision: str = "a71c92e4f530"
down_revision: Union[str, None] = "36db8d2b89a6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_medical_record_appointment",
        "medical_records",
        ["appointment_id"]
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_medical_record_appointment",
        "medical_records",
        type_="unique"
    )