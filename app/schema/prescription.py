from pydantic import BaseModel, ConfigDict, Field, model_validator


class PrescriptionBase(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    medical_record_id: int = Field(gt=0)
    medicine_name: str = Field(min_length=1, max_length=200)
    dosage: str = Field(min_length=1, max_length=100)
    frequency: str = Field(min_length=1, max_length=100)
    duration: str = Field(min_length=1, max_length=100)
    instructions: str | None = Field(default=None, max_length=300)


class PrescriptionCreate(PrescriptionBase):
    prescribed_quantity: int = Field(gt=0)


class PrescriptionUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    medicine_name: str | None = Field(default=None, min_length=1, max_length=200)
    prescribed_quantity: int | None = Field(default=None, gt=0)
    dosage: str | None = Field(default=None, min_length=1, max_length=100)
    frequency: str | None = Field(default=None, min_length=1, max_length=100)
    duration: str | None = Field(default=None, min_length=1, max_length=100)
    instructions: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def validate_update_fields(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        for field_name in self.model_fields_set:
            if getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null")

        return self


class PrescriptionResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        extra="forbid",
    )

    id: int
    medical_record_id: int
    medicine_name: str
    prescribed_quantity: int | None
    dosage: str
    frequency: str
    duration: str
    instructions: str | None
    is_active: bool
