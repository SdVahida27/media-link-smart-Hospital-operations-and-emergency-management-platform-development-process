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


class NursingNote(Base):
    __tablename__ = "nursing_notes"

    __table_args__ = (
        CheckConstraint(
            "note_type IN ('OBSERVATION', 'CARE', 'PROGRESS', 'INCIDENT')",
            name="ck_nursing_notes_type_valid",
        ),
        CheckConstraint(
            "length(trim(note)) > 0",
            name="ck_nursing_notes_note_not_empty",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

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

    note_type = Column(
        String(20),
        nullable=False,
    )

    note = Column(
        Text,
        nullable=False,
    )

    recorded_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    patient = relationship("Patient")
    nurse = relationship("Nurse")
    hospital = relationship("Hospital")