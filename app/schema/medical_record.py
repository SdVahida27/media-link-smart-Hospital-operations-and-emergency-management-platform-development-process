
from pydantic import BaseModel, ConfigDict, Field, model_validator


class MedicalRecordBase(BaseModel):
    appointment_id: int = Field(gt=0)
    patient_id: int = Field(gt=0)
    doctor_id: int = Field(gt=0)

    symptoms: str = Field(min_length=1)
    diagnosis: str = Field(min_length=1)
    treatment: str = Field(min_length=1)

    notes: str | None = None

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )


class MedicalRecordCreate(MedicalRecordBase):
    pass


class MedicalRecordUpdate(BaseModel):
    symptoms: str | None = Field(default=None, min_length=1)
    diagnosis: str | None = Field(default=None, min_length=1)
    treatment: str | None = Field(default=None, min_length=1)
    notes: str | None = None

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    @model_validator(mode="before")
    @classmethod
    def reject_null_required_fields(cls, values):
        if isinstance(values, dict):
            for field in ("symptoms", "diagnosis", "treatment"):
                if field in values and values[field] is None:
                    raise ValueError(f"{field} cannot be null")
        return values


class MedicalRecordResponse(MedicalRecordBase):
    id: int
    is_active: bool

    model_config = ConfigDict(
        from_attributes=True
    )
