from datetime import date, datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


class DischargeSummaryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    admission_id: int = Field(gt=0)

    final_diagnosis: str = Field(min_length=1, max_length=5000)
    treatment_summary: str = Field(min_length=1, max_length=10000)

    discharge_medications: str | None = Field(
        default=None,
        max_length=10000,
    )

    condition_at_discharge: str = Field(
        min_length=1,
        max_length=100,
    )

    follow_up_instructions: str = Field(
        min_length=1,
        max_length=10000,
    )

    @field_validator(
        "final_diagnosis",
        "treatment_summary",
        "discharge_medications",
        "condition_at_discharge",
        "follow_up_instructions",
    )
    @classmethod
    def validate_text(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("Text cannot contain only whitespace")
        return value


class DischargeSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    admission_id: int
    patient_id: int
    doctor_id: int
    hospital_id: int

    final_diagnosis: str
    treatment_summary: str
    discharge_medications: str | None
    condition_at_discharge: str
    follow_up_instructions: str

    discharge_date: date | None
    is_active: bool
    created_at: datetime
