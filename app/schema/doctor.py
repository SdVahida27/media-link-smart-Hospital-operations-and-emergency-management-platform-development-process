
from pydantic import BaseModel, Field, ConfigDict


# ============================================================
# BASE
# ============================================================

class DoctorBase(BaseModel):

    model_config = ConfigDict(str_strip_whitespace=True)

    user_id: int = Field(gt=0)
    department_id: int = Field(gt=0)
    specialization: str = Field(
    min_length=1,
    max_length=150,
    pattern=r".*\S.*"
)

    qualification: str = Field(
    min_length=1,
    max_length=200,
    pattern=r".*\S.*"
)
    experience: int = Field(ge=0)
    consultation_fee: int = Field(ge=0)


# ============================================================
# CREATE DOCTOR
# ============================================================

class DoctorCreate(DoctorBase):
    pass


# ============================================================
# UPDATE DOCTOR
# ============================================================
class DoctorUpdate(BaseModel):
    model_config = ConfigDict(
    str_strip_whitespace=True,
    extra="forbid"
)

    department_id: int = Field(gt=0)

    specialization: str = Field(
        min_length=1,
        max_length=150,
        pattern=r".*\S.*"
    )

    qualification: str = Field(
        min_length=1,
        max_length=200,
        pattern=r".*\S.*"
    )

    experience: int = Field(ge=0)
    consultation_fee: int = Field(ge=0)
    # ============================================================
# RESPONSE
# ============================================================

class DoctorResponse(DoctorBase):
    id: int
    is_active: bool

    model_config = ConfigDict(
        from_attributes=True,
        str_strip_whitespace=True
    )
