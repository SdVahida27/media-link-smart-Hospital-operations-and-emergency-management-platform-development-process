
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class Nurse(Base):
    __tablename__ = "nurses"

    __table_args__ = (
        CheckConstraint(
            "experience >= 0 AND experience <= 60",
            name="ck_nurses_experience_range",
        ),
        CheckConstraint(
            "length(trim(qualification)) > 0",
            name="ck_nurses_qualification_not_empty",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        unique=True,
    )

    department_id = Column(
        Integer,
        ForeignKey("departments.id"),
        nullable=False,
    )

    qualification = Column(
        String(100),
        nullable=False,
    )

    experience = Column(
        Integer,
        nullable=False,
    )

    is_active = Column(
        Boolean,
        default=True,
        nullable=False,
    )

    user = relationship(
        "User",
        back_populates="nurse",
    )

    department = relationship(
        "Department",
        back_populates="nurses",
    )
