from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class MedicineReorderReceiptCreate(BaseModel):
    quantity_received: int = Field(gt=0)
    received_date: date
    remarks: str | None = None


class MedicineReorderReceiptResponse(BaseModel):
    id: int
    reorder_request_id: int
    quantity_received: int
    received_date: date
    received_by: int
    stock_transaction_id: int
    remarks: str | None

    model_config = ConfigDict(from_attributes=True)