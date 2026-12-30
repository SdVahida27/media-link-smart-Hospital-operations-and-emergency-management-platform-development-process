from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "d295bd48b394"
down_revision = "7c96913c195e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "prescriptions",
        sa.Column("prescribed_quantity", sa.Integer(), nullable=True),
    )

    op.create_check_constraint(
        "ck_prescriptions_prescribed_quantity_positive",
        "prescriptions",
        "prescribed_quantity IS NULL OR prescribed_quantity > 0",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_prescriptions_prescribed_quantity_positive",
        "prescriptions",
        type_="check",
    )
    op.drop_column("prescriptions", "prescribed_quantity")
