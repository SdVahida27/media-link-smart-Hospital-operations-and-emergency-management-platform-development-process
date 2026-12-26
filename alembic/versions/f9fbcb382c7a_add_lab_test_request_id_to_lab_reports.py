
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "f9fbcb382c7a"
down_revision = "f4af6f062287"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    # Check whether the column already exists.
    columns = {
        column["name"]
        for column in inspector.get_columns("lab_reports")
    }

    if "lab_test_request_id" not in columns:
        op.add_column(
            "lab_reports",
            sa.Column(
                "lab_test_request_id",
                sa.Integer(),
                nullable=True,
            ),
        )

    # Check whether the foreign key already exists.
    inspector = inspect(bind)
    foreign_keys = inspector.get_foreign_keys("lab_reports")

    matching_fk = any(
        fk.get("constrained_columns") == ["lab_test_request_id"]
        and fk.get("referred_table") == "lab_test_requests"
        and fk.get("referred_columns") == ["id"]
        for fk in foreign_keys
    )

    if not matching_fk:
        op.create_foreign_key(
            "fk_lab_reports_lab_test_request_id_lab_test_requests",
            "lab_reports",
            "lab_test_requests",
            ["lab_test_request_id"],
            ["id"],
        )


def downgrade() -> None:
    # This migration reconciles schema differences between databases.
    # Existing column and foreign key may predate this migration.
    # Do not remove them during downgrade.
    pass
