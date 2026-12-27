from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class MedicationAdministration(Base):
    __tablename__ = "medication_administrations"

    __table_args__ = (
        CheckConstraint(
            "status IN ('GIVEN', 'NOT_GIVEN', 'REFUSED', 'HELD')",
            name="ck_medication_administrations_status_valid",
        ),
        CheckConstraint(
            "length(trim(dose)) > 0",
            name="ck_medication_administrations_dose_not_empty",
        ),
        CheckConstraint(
            """
            (status = 'GIVEN' AND administered_at IS NOT NULL)
            OR
            (
                status IN ('NOT_GIVEN', 'REFUSED', 'HELD')
                AND administered_at IS NULL
                AND reason IS NOT NULL
                AND length(trim(reason)) > 0
            )
            """,
            name="ck_medication_administrations_status_details",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    prescription_id = Column(
        Integer,
        ForeignKey("prescriptions.id"),
        nullable=False,
        index=True,
    )

    dispensing_id = Column(
        Integer,
        ForeignKey("medicine_dispensings.id"),
        nullable=False,
        index=True,
    )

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

    medicine_id = Column(
        Integer,
        ForeignKey("medicines.id"),
        nullable=False,
        index=True,
    )

    nurse_id = Column(
        Integer,
        ForeignKey("nurses.id"),
        nullable=False,
        index=True,
    )

    hospital_id = Column(
        Integer,
        ForeignKey("hospitals.id"),
        nullable=False,
        index=True,
    )

    scheduled_at = Column(
        DateTime(timezone=True),
        nullable=False,
    )

    administered_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    dose = Column(
        String(100),
        nullable=False,
    )

    status = Column(
        String(20),
        nullable=False,
    )

    reason = Column(
        Text,
        nullable=True,
    )

    remarks = Column(
        Text,
        nullable=True,
    )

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

    prescription = relationship("Prescription")
    dispensing = relationship("MedicineDispensing")
    admission = relationship("Admission")
    patient = relationship("User")
    medicine = relationship("Medicine")
    nurse = relationship("Nurse")
    hospital = relationship("Hospital")