from sqlalchemy import Boolean, Column, Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.core.database import Base


class MedicineReorderRequest(Base):
    __tablename__ = "medicine_reorder_requests"

    id = Column(Integer, primary_key=True, index=True)

    medicine_id = Column(
        Integer,
        ForeignKey("medicines.id"),
        nullable=False
    )

    requested_quantity = Column(
        Integer,
        nullable=False
    )

    reason = Column(
        Text,
        nullable=True
    )

    status = Column(
        String(30),
        default="PENDING",
        nullable=False
    )

    requested_by = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False
    )

    requested_date = Column(
        Date,
        nullable=False
    )

    approved_by = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True
    )

    approved_date = Column(
        Date,
        nullable=True
    )

    is_active = Column(
        Boolean,
        default=True
    )

    medicine = relationship("Medicine")

    requester = relationship(
        "User",
        foreign_keys=[requested_by]
    )

    approver = relationship(
        "User",
        foreign_keys=[approved_by]
    )