from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class DischargeSummary(Base):
    __tablename__ = "discharge_summaries"

    __table_args__ = (
        UniqueConstraint(
            "admission_id",
            name="uq_discharge_summary_admission",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    admission_id = Column(
        Integer,
        ForeignKey("admissions.id"),
        nullable=False,
        index=True,
    )

    patient_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    doctor_id = Column(
        Integer,
        ForeignKey("doctors.id"),
        nullable=False,
        index=True,
    )

    hospital_id = Column(
        Integer,
        ForeignKey("hospitals.id"),
        nullable=False,
        index=True,
    )

    final_diagnosis = Column(Text, nullable=False)
    treatment_summary = Column(Text, nullable=False)
    discharge_medications = Column(Text, nullable=True)
    condition_at_discharge = Column(String(100), nullable=False)
    follow_up_instructions = Column(Text, nullable=False)

    discharge_date = Column(Date, nullable=True)

    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    admission = relationship("Admission")
    patient = relationship("User")
    doctor = relationship("Doctor")
    hospital = relationship("Hospital")
