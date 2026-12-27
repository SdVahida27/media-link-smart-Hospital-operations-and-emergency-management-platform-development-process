
from pydantic import BaseModel, ConfigDict


class PatientBase(BaseModel):
    blood_group: str | None = None
    date_of_birth: str | None = None
    gender: str | None = None
    address: str | None = None
    emergency_contact: str | None = None


class PatientCreate(PatientBase):
    model_config = ConfigDict(extra="forbid")

    user_id: int


class PatientUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    blood_group: str | None = None
    date_of_birth: str | None = None
    gender: str | None = None
    address: str | None = None
    emergency_contact: str | None = None
    is_active: bool | None = None


class PatientResponse(PatientBase):
    id: int
    user_id: int
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
