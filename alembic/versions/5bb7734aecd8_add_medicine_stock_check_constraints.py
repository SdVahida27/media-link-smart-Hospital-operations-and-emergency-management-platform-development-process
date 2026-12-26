
"""add medicine stock check constraints

Revision ID: 5bb7734aecd8
Revises: create_reorder_receipts
"""

from alembic import op


revision = "5bb7734aecd8"
down_revision = "create_reorder_receipts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Medicine stock cannot be negative
    op.create_check_constraint(
        "ck_medicines_quantity_nonnegative",
        "medicines",
        "quantity >= 0",
    )

    # Reorder level cannot be negative
    op.create_check_constraint(
        "ck_medicines_reorder_level_nonnegative",
        "medicines",
        "reorder_level >= 0",
    )

    # Stock transaction quantity must be positive
    op.create_check_constraint(
        "ck_medicine_stock_transactions_quantity_positive",
        "medicine_stock_transactions",
        "quantity > 0",
    )

    # Only IN and OUT transaction types are allowed
    op.create_check_constraint(
        "ck_medicine_stock_transactions_type_valid",
        "medicine_stock_transactions",
        "transaction_type IN ('IN', 'OUT')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_medicine_stock_transactions_type_valid",
        "medicine_stock_transactions",
        type_="check",
    )

    op.drop_constraint(
        "ck_medicine_stock_transactions_quantity_positive",
        "medicine_stock_transactions",
        type_="check",
    )

    op.drop_constraint(
        "ck_medicines_reorder_level_nonnegative",
        "medicines",
        type_="check",
    )

    op.drop_constraint(
        "ck_medicines_quantity_nonnegative",
        "medicines",
        type_="check",
    )
