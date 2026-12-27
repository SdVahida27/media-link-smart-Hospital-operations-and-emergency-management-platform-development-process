
from pydantic import BaseModel, ConfigDict, Field, field_validator


# ============================================================
# BASE SCHEMA
# ============================================================

class NurseBase(BaseModel):

    model_config = ConfigDict(extra="forbid")

    user_id: int = Field(gt=0)
    department_id: int = Field(gt=0)

    qualification: str = Field(
        min_length=1,
        max_length=100,
    )

    experience: int = Field(
        ge=0,
        le=60,
    )

    @field_validator("qualification")
    @classmethod
    def validate_qualification(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Qualification cannot be empty")

        return value


# ============================================================
# CREATE NURSE
# ============================================================

class NurseCreate(NurseBase):
    pass


# ============================================================
# UPDATE NURSE
# ============================================================

class NurseUpdate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    department_id: int = Field(gt=0)

    qualification: str = Field(
        min_length=1,
        max_length=100,
    )

    experience: int = Field(
        ge=0,
        le=60,
    )

    is_active: bool

    @field_validator("qualification")
    @classmethod
    def validate_qualification(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Qualification cannot be empty")

        return value


# ============================================================
# RESPONSE
# ============================================================

class NurseResponse(NurseBase):

    id: int
    is_active: bool

    model_config = ConfigDict(
        from_attributes=True,
        extra="forbid",
    )
