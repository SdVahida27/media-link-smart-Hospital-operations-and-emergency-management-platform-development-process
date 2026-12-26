from pydantic import BaseModel


class HospitalLocationCreate(BaseModel):
    hospital_id: int
    name: str
    location_type: str
    floor_number: int | None = None
    room_number: str | None = None
    description: str | None = None
    x_coordinate: float | None = None
    y_coordinate: float | None = None


class HospitalLocationUpdate(BaseModel):
    name: str | None = None
    location_type: str | None = None
    floor_number: int | None = None
    room_number: str | None = None
    description: str | None = None
    x_coordinate: float | None = None
    y_coordinate: float | None = None


class HospitalLocationResponse(BaseModel):
    id: int
    hospital_id: int
    name: str
    location_type: str
    floor_number: int | None
    room_number: str | None
    description: str | None
    x_coordinate: float | None
    y_coordinate: float | None
    is_active: bool

    class Config:
        from_attributes = True