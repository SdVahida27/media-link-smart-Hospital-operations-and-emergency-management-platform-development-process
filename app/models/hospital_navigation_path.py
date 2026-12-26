
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)

from app.core.database import Base


class HospitalNavigationPath(Base):
    __tablename__ = "hospital_navigation_paths"

    id = Column(Integer, primary_key=True, index=True)

    hospital_id = Column(
        Integer,
        ForeignKey("hospitals.id"),
        nullable=False,
    )

    from_location_id = Column(
        Integer,
        ForeignKey("hospital_locations.id"),
        nullable=False,
    )

    to_location_id = Column(
        Integer,
        ForeignKey("hospital_locations.id"),
        nullable=False,
    )

    distance = Column(Float, nullable=False)

    path_type = Column(String(20), nullable=False)

    is_accessible = Column(Boolean, nullable=False, default=True)

    is_active = Column(Boolean, nullable=False, default=True)

    created_at = Column(
        DateTime,
        server_default=func.now(),
    )

    __table_args__ = (
        UniqueConstraint(
            "hospital_id",
            "from_location_id",
            "to_location_id",
            name="unique_navigation_path",
        ),
        CheckConstraint(
            "distance > 0",
            name="positive_path_distance",
        ),
        CheckConstraint(
            "from_location_id <> to_location_id",
            name="different_navigation_locations",
        ),
        CheckConstraint(
            "path_type IN ('corridor', 'stairs', 'elevator')",
            name="valid_navigation_path_type",
        ),
    )
