
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


AdministrationStatus = Literal[
    "GIVEN",
    "NOT_GIVEN",
    "REFUSED",
    "HELD",
]


class MedicationAdministrationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prescription_id: int = Field(gt=0)
    dispensing_id: int = Field(gt=0)
    admission_id: int = Field(gt=0)

    scheduled_at: datetime
    administered_at: datetime | None = None

    dose: str = Field(min_length=1, max_length=100)
    status: AdministrationStatus

    reason: str | None = Field(default=None, max_length=2000)
    remarks: str | None = Field(default=None, max_length=2000)

    @field_validator("dose")
    @classmethod
    def validate_dose(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Dose cannot be empty")
        return value

    @field_validator("reason", "remarks")
    @classmethod
    def validate_optional_text(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("Text cannot contain only whitespace")
        return value

    @field_validator("scheduled_at", "administered_at")
    @classmethod
    def validate_datetime_timezone(
        cls,
        value: datetime | None,
    ) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("Datetime must include timezone information")
        return value

    @model_validator(mode="after")
    def validate_status_details(self):
        if self.status == "GIVEN":
            if self.administered_at is None:
                raise ValueError(
                    "Administered time is required when status is GIVEN"
                )

        else:
            if self.administered_at is not None:
                raise ValueError(
                    "Administered time must be empty when medicine was not given"
                )

            if not self.reason:
                raise ValueError(
                    "Reason is required when status is NOT_GIVEN, REFUSED or HELD"
                )

        return self


class MedicationAdministrationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    prescription_id: int
    dispensing_id: int
    admission_id: int
    patient_id: int
    medicine_id: int
    nurse_id: int
    hospital_id: int

    scheduled_at: datetime
    administered_at: datetime | None

    dose: str
    status: AdministrationStatus
    reason: str | None
    remarks: str | None

    is_active: bool
    created_at: datetime
