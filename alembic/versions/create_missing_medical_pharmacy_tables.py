
from alembic import op
import sqlalchemy as sa


revision = "create_missing_tables"
down_revision = "a71c92e4f530"
branch_labels = None
depends_on = None


def upgrade():
    # 1. Medicines
    op.create_table(
        "medicines",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("hospital_id", sa.Integer(), nullable=False),
        sa.Column("medicine_name", sa.String(200), nullable=False),
        sa.Column("generic_name", sa.String(200), nullable=True),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("manufacturer", sa.String(200), nullable=True),
        sa.Column("unit", sa.String(50), nullable=False),
        sa.Column("quantity", sa.Integer(), server_default="0", nullable=False),
        sa.Column("reorder_level", sa.Integer(), server_default="10", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=True),
    )

    # 2. Medicine stock transactions
    op.create_table(
        "medicine_stock_transactions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "medicine_id", sa.Integer(),
            sa.ForeignKey("medicines.id", name="fk_stock_transaction_medicine"),
            nullable=False,
        ),
        sa.Column("transaction_type", sa.String(20), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("transaction_date", sa.Date(), nullable=False),
        sa.Column(
            "performed_by", sa.Integer(),
            sa.ForeignKey("users.id", name="fk_stock_transaction_user"),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=True),
    )

    # 3. Medicine reorder requests
    op.create_table(
        "medicine_reorder_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "medicine_id", sa.Integer(),
            sa.ForeignKey("medicines.id", name="fk_reorder_medicine"),
            nullable=False,
        ),
        sa.Column("requested_quantity", sa.Integer(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("status", sa.String(30), server_default="PENDING", nullable=False),
        sa.Column(
            "requested_by", sa.Integer(),
            sa.ForeignKey("users.id", name="fk_reorder_requested_by"),
            nullable=False,
        ),
        sa.Column("requested_date", sa.Date(), nullable=False),
        sa.Column(
            "approved_by", sa.Integer(),
            sa.ForeignKey("users.id", name="fk_reorder_approved_by"),
            nullable=True,
        ),
        sa.Column("approved_date", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=True),
    )

    # 4. Medicine dispensings
    op.create_table(
        "medicine_dispensings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "prescription_id", sa.Integer(),
            sa.ForeignKey("prescriptions.id", name="fk_dispensing_prescription"),
            nullable=False,
        ),
        sa.Column(
            "patient_id", sa.Integer(),
            sa.ForeignKey("users.id", name="fk_dispensing_patient"),
            nullable=False,
        ),
        sa.Column(
            "medicine_id", sa.Integer(),
            sa.ForeignKey("medicines.id", name="fk_dispensing_medicine"),
            nullable=False,
        ),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column(
            "dispensed_by", sa.Integer(),
            sa.ForeignKey("users.id", name="fk_dispensing_user"),
            nullable=False,
        ),
        sa.Column("dispensed_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(30), server_default="DISPENSED", nullable=False),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=True),
    )

    # 5. Hospital locations
    op.create_table(
        "hospital_locations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "hospital_id", sa.Integer(),
            sa.ForeignKey("hospitals.id", name="fk_hospital_location_hospital"),
            nullable=False,
        ),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("location_type", sa.String(50), nullable=False),
        sa.Column("floor_number", sa.Integer(), nullable=True),
        sa.Column("room_number", sa.String(50), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("x_coordinate", sa.Float(), nullable=True),
        sa.Column("y_coordinate", sa.Float(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=True),
    )

    # 6. Lab test requests
    op.create_table(
        "lab_test_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "medical_record_id", sa.Integer(),
            sa.ForeignKey("medical_records.id", name="fk_lab_test_request_medical_record"),
            nullable=False,
        ),
        sa.Column(
            "patient_id", sa.Integer(),
            sa.ForeignKey("users.id", name="fk_lab_test_request_patient"),
            nullable=False,
        ),
        sa.Column(
            "doctor_id", sa.Integer(),
            sa.ForeignKey("doctors.id", name="fk_lab_test_request_doctor"),
            nullable=False,
        ),
        sa.Column("test_name", sa.String(200), nullable=False),
        sa.Column("clinical_reason", sa.Text(), nullable=True),
        sa.Column("priority", sa.String(30), server_default="NORMAL", nullable=False),
        sa.Column("status", sa.String(30), server_default="REQUESTED", nullable=False),
        sa.Column("requested_date", sa.Date(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=True),
    )


def downgrade():
    op.drop_table("lab_test_requests")
    op.drop_table("hospital_locations")
    op.drop_table("medicine_dispensings")
    op.drop_table("medicine_reorder_requests")
    op.drop_table("medicine_stock_transactions")
    op.drop_table("medicines")
