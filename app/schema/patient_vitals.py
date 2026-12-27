from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class PatientVitalsCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_id: int = Field(gt=0)

    systolic_bp: int = Field(ge=40, le=300)
    diastolic_bp: int = Field(ge=20, le=200)

    pulse_rate: int = Field(ge=20, le=250)
    temperature: float = Field(ge=25, le=45)
    spo2: int = Field(ge=0, le=100)
    respiratory_rate: int = Field(ge=4, le=60)

    height_cm: float | None = Field(default=None, ge=30, le=250)
    weight_kg: float | None = Field(default=None, ge=0.5, le=500)

    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_blood_pressure(self):
        if self.systolic_bp <= self.diastolic_bp:
            raise ValueError(
                "Systolic BP must be greater than diastolic BP"
            )
        return self

    @field_validator("temperature", "height_cm", "weight_kg")
    @classmethod
    def validate_finite_numbers(cls, value):
        if value is not None:
            import math
            if not math.isfinite(value):
                raise ValueError("Value must be a finite number")
        return value

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, value):
        if value is not None:
            value = value.strip()
            return value or None
        return value


class PatientVitalsResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        extra="forbid",
    )

    id: int
    patient_id: int
    nurse_id: int
    hospital_id: int

    systolic_bp: int
    diastolic_bp: int
    pulse_rate: int
    temperature: float
    spo2: int
    respiratory_rate: int

    height_cm: float | None
    weight_kg: float | None
    notes: str | None
    recorded_at: datetime
