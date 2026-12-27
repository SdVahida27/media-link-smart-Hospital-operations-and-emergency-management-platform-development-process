from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


NoteType = Literal[
    "OBSERVATION",
    "CARE",
    "PROGRESS",
    "INCIDENT",
]


class NursingNoteCreate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    patient_id: int = Field(gt=0)

    note_type: NoteType

    note: str = Field(
        min_length=1,
        max_length=5000,
    )

    @field_validator("note")
    @classmethod
    def validate_note(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Nursing note cannot be empty")

        return value


class NursingNoteResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: int
    nurse_id: int
    hospital_id: int

    note_type: NoteType
    note: str

    recorded_at: datetime
    is_active: bool