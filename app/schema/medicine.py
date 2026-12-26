
from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# BASE SCHEMA
# ============================================================

class MedicineBase(BaseModel):
    hospital_id: int
    medicine_name: str = Field(min_length=1, max_length=200)
    generic_name: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=100)
    manufacturer: str | None = Field(default=None, max_length=200)
    unit: str = Field(min_length=1, max_length=50)
    quantity: int = Field(default=0, ge=0)
    reorder_level: int = Field(default=10, ge=0)


# ============================================================
# CREATE MEDICINE
# Opening quantity is allowed during creation.
# Router must create an opening stock transaction.
# ============================================================

class MedicineCreate(MedicineBase):
    pass


# ============================================================
# UPDATE MEDICINE
# Quantity cannot be directly modified.
# Stock changes must use Medicine Stock transactions.
# ============================================================

class MedicineUpdate(BaseModel):
    medicine_name: str | None = Field(
        default=None, min_length=1, max_length=200
    )
    generic_name: str | None = Field(
        default=None, max_length=200
    )
    category: str | None = Field(
        default=None, max_length=100
    )
    manufacturer: str | None = Field(
        default=None, max_length=200
    )
    unit: str | None = Field(
        default=None, min_length=1, max_length=50
    )
    reorder_level: int | None = Field(
        default=None, ge=0
    )


# ============================================================
# RESPONSE
# ============================================================

class MedicineResponse(MedicineBase):
    id: int
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
