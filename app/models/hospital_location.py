from sqlalchemy import Boolean, Column, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.core.database import Base


class HospitalLocation(Base):
    __tablename__ = "hospital_locations"

    id = Column(Integer, primary_key=True, index=True)

    hospital_id = Column(
        Integer,
        ForeignKey("hospitals.id"),
        nullable=False
    )

    name = Column(
        String(150),
        nullable=False
    )

    location_type = Column(
        String(50),
        nullable=False
    )

    floor_number = Column(
        Integer,
        nullable=True
    )

    room_number = Column(
        String(50),
        nullable=True
    )

    description = Column(
        Text,
        nullable=True
    )

    x_coordinate = Column(
        Float,
        nullable=True
    )

    y_coordinate = Column(
        Float,
        nullable=True
    )

    is_active = Column(
        Boolean,
        default=True
    )

    hospital = relationship("Hospital")