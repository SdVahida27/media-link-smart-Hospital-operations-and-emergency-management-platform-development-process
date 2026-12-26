
from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class MedicineStockTransactionCreate(BaseModel):
    medicine_id: int = Field(gt=0)
    transaction_type: str = Field(min_length=2, max_length=20)
    quantity: int = Field(gt=0)
    reason: str | None = None
    transaction_date: date


class MedicineStockTransactionResponse(BaseModel):
    id: int
    medicine_id: int
    transaction_type: str
    quantity: int
    reason: str | None
    transaction_date: date
    performed_by: int
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
