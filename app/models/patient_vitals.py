from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class PatientVitals(Base):
    __tablename__ = "patient_vitals"

    __table_args__ = (
        CheckConstraint(
            "systolic_bp BETWEEN 40 AND 300",
            name="ck_vitals_systolic_bp_range",
        ),
        CheckConstraint(
            "diastolic_bp BETWEEN 20 AND 200",
            name="ck_vitals_diastolic_bp_range",
        ),
        CheckConstraint(
            "systolic_bp > diastolic_bp",
            name="ck_vitals_systolic_gt_diastolic",
        ),
        CheckConstraint(
            "pulse_rate BETWEEN 20 AND 250",
            name="ck_vitals_pulse_rate_range",
        ),
        CheckConstraint(
            "temperature BETWEEN 25 AND 45",
            name="ck_vitals_temperature_range",
        ),
        CheckConstraint(
            "spo2 BETWEEN 0 AND 100",
            name="ck_vitals_spo2_range",
        ),
        CheckConstraint(
            "respiratory_rate BETWEEN 4 AND 60",
            name="ck_vitals_respiratory_rate_range",
        ),
        CheckConstraint(
            "height_cm IS NULL OR height_cm BETWEEN 30 AND 250",
            name="ck_vitals_height_range",
        ),
        CheckConstraint(
            "weight_kg IS NULL OR weight_kg BETWEEN 0.5 AND 500",
            name="ck_vitals_weight_range",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    patient_id = Column(
        Integer,
        ForeignKey("patients.id"),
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

    systolic_bp = Column(Integer, nullable=False)
    diastolic_bp = Column(Integer, nullable=False)
    pulse_rate = Column(Integer, nullable=False)
    temperature = Column(Float, nullable=False)
    spo2 = Column(Integer, nullable=False)
    respiratory_rate = Column(Integer, nullable=False)

    height_cm = Column(Float, nullable=True)
    weight_kg = Column(Float, nullable=True)

    notes = Column(String(1000), nullable=True)

    recorded_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    patient = relationship("Patient")
    nurse = relationship("Nurse")
    hospital = relationship("Hospital")
