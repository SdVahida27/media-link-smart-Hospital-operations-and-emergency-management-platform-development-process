from datetime import date
from pydantic import BaseModel


class MedicineReorderRequestCreate(BaseModel):
    medicine_id: int
    requested_quantity: int
    reason: str | None = None
    requested_date: date


class MedicineReorderRequestResponse(BaseModel):
    id: int
    medicine_id: int
    requested_quantity: int
    reason: str | None
    status: str
    requested_by: int
    requested_date: date
    approved_by: int | None
    approved_date: date | None
    is_active: bool

    class Config:
        from_attributes = True


class MedicineReorderStatusUpdate(BaseModel):
    status: str