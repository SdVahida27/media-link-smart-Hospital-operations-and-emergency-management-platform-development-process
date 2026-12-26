from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Integer,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class MedicineReorderReceipt(Base):
    __tablename__ = "medicine_reorder_receipts"

    __table_args__ = (
        CheckConstraint(
            "quantity_received > 0",
            name="ck_reorder_receipt_quantity_positive",
        ),
        UniqueConstraint(
            "stock_transaction_id",
            name="uq_reorder_receipt_stock_transaction",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    reorder_request_id = Column(
        Integer,
        ForeignKey(
            "medicine_reorder_requests.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    quantity_received = Column(Integer, nullable=False)
    received_date = Column(Date, nullable=False)

    received_by = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
    )

    stock_transaction_id = Column(
        Integer,
        ForeignKey(
            "medicine_stock_transactions.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    remarks = Column(Text, nullable=True)

    reorder_request = relationship("MedicineReorderRequest")
    receiver = relationship("User")
    stock_transaction = relationship("MedicineStockTransaction")