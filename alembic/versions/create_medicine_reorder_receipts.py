from alembic import op
import sqlalchemy as sa


revision = "create_reorder_receipts"
down_revision = "create_missing_tables"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "medicine_reorder_receipts",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),

        sa.Column(
            "reorder_request_id",
            sa.Integer(),
            sa.ForeignKey(
                "medicine_reorder_requests.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        ),

        sa.Column("quantity_received", sa.Integer(), nullable=False),
        sa.Column("received_date", sa.Date(), nullable=False),

        sa.Column(
            "received_by",
            sa.Integer(),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),

        sa.Column(
            "stock_transaction_id",
            sa.Integer(),
            sa.ForeignKey(
                "medicine_stock_transactions.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        ),

        sa.Column("remarks", sa.Text(), nullable=True),

        sa.CheckConstraint(
            "quantity_received > 0",
            name="ck_reorder_receipt_quantity_positive",
        ),

        sa.UniqueConstraint(
            "stock_transaction_id",
            name="uq_reorder_receipt_stock_transaction",
        ),
    )

    op.create_index(
        "ix_medicine_reorder_receipts_reorder_request_id",
        "medicine_reorder_receipts",
        ["reorder_request_id"],
    )


def downgrade():
    op.drop_index(
        "ix_medicine_reorder_receipts_reorder_request_id",
        table_name="medicine_reorder_receipts",
    )

    op.drop_table("medicine_reorder_receipts")