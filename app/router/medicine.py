
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.core.auth import get_current_user
from app.core.database import DBSessionDep

from app.models.medicine import Medicine
from app.models.medicine_stock_transaction import MedicineStockTransaction
from app.models.user import User

from app.schema.medicine import (
    MedicineCreate,
    MedicineUpdate,
    MedicineResponse,
)


router = APIRouter(
    prefix="/api/medicines",
    tags=["Medicines"],
)


# ============================================================
# COMMON VALIDATION
# ============================================================

def validate_active_user(current_user: User):
    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot access medicine inventory"
        )


def validate_hospital_user(current_user: User):
    if current_user.hospital_id is None:
        raise HTTPException(
            status_code=403,
            detail="You are not assigned to a hospital"
        )


# ============================================================
# CREATE MEDICINE
# Hospital Admin / Pharmacist
#
# Opening stock is recorded automatically.
# ============================================================

@router.post(
    "/",
    response_model=MedicineResponse
)
async def create_medicine(
    medicine: MedicineCreate,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    validate_active_user(current_user)

    if current_user.role_id not in [2, 7]:
        raise HTTPException(
            status_code=403,
            detail="Only Hospital Admin or Pharmacist can create medicines"
        )

    validate_hospital_user(current_user)

    if medicine.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only create medicines for your own hospital"
        )

    if medicine.quantity < 0:
        raise HTTPException(
            status_code=400,
            detail="Quantity cannot be negative"
        )

    if medicine.reorder_level < 0:
        raise HTTPException(
            status_code=400,
            detail="Reorder level cannot be negative"
        )

    new_medicine = Medicine(
        hospital_id=current_user.hospital_id,
        medicine_name=medicine.medicine_name.strip(),
        generic_name=medicine.generic_name,
        category=medicine.category,
        manufacturer=medicine.manufacturer,
        unit=medicine.unit.strip(),
        quantity=medicine.quantity,
        reorder_level=medicine.reorder_level,
        is_active=True,
    )

    try:
        db.add(new_medicine)

        # Generate medicine ID before creating stock transaction.
        await db.flush()

        # Record opening stock.
        if medicine.quantity > 0:
            opening_transaction = MedicineStockTransaction(
                medicine_id=new_medicine.id,
                transaction_type="IN",
                quantity=medicine.quantity,
                reason="Opening stock during medicine creation",
                transaction_date=date.today(),
                performed_by=current_user.id,
                is_active=True,
            )

            db.add(opening_transaction)

        await db.commit()
        await db.refresh(new_medicine)

        return new_medicine

    except Exception:
        await db.rollback()
        raise


# ============================================================
# GET ALL MEDICINES
# Super Admin -> All hospitals
# Admin / Nurse / Pharmacist -> Own hospital
# ============================================================

@router.get(
    "/",
    response_model=list[MedicineResponse]
)
async def get_medicines(
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    validate_active_user(current_user)

    query = select(Medicine).where(
        Medicine.is_active == True
    )

    if current_user.role_id == 1:
        pass

    elif current_user.role_id in [2, 4, 7]:
        validate_hospital_user(current_user)

        query = query.where(
            Medicine.hospital_id == current_user.hospital_id
        )

    else:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to view medicine inventory"
        )

    result = await db.execute(query)

    return result.scalars().all()


# ============================================================
# GET LOW STOCK MEDICINES
# ============================================================

@router.get(
    "/low-stock",
    response_model=list[MedicineResponse]
)
async def get_low_stock_medicines(
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    validate_active_user(current_user)

    if current_user.role_id not in [1, 2, 7]:
        raise HTTPException(
            status_code=403,
            detail="Only Super Admin, Hospital Admin or Pharmacist can view low stock medicines"
        )

    query = select(Medicine).where(
        Medicine.is_active == True,
        Medicine.quantity <= Medicine.reorder_level
    )

    if current_user.role_id != 1:
        validate_hospital_user(current_user)

        query = query.where(
            Medicine.hospital_id == current_user.hospital_id
        )

    result = await db.execute(query)

    return result.scalars().all()


# ============================================================
# GET MEDICINE BY ID
# ============================================================

@router.get(
    "/{medicine_id}",
    response_model=MedicineResponse
)
async def get_medicine(
    medicine_id: int,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    validate_active_user(current_user)

    result = await db.execute(
        select(Medicine).where(
            Medicine.id == medicine_id,
            Medicine.is_active == True
        )
    )

    medicine = result.scalar_one_or_none()

    if medicine is None:
        raise HTTPException(
            status_code=404,
            detail="Medicine not found"
        )

    if current_user.role_id == 1:
        return medicine

    if current_user.role_id not in [2, 4, 7]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to view this medicine"
        )

    validate_hospital_user(current_user)

    if medicine.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only view medicines from your own hospital"
        )

    return medicine


# ============================================================
# UPDATE MEDICINE
#
# Quantity cannot be updated here.
# Use Medicine Stock API for stock changes.
# ============================================================

@router.put(
    "/{medicine_id}",
    response_model=MedicineResponse
)
async def update_medicine(
    medicine_id: int,
    medicine_data: MedicineUpdate,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    validate_active_user(current_user)

    if current_user.role_id not in [2, 7]:
        raise HTTPException(
            status_code=403,
            detail="Only Hospital Admin or Pharmacist can update medicines"
        )

    validate_hospital_user(current_user)

    result = await db.execute(
        select(Medicine).where(
            Medicine.id == medicine_id,
            Medicine.is_active == True
        )
    )

    medicine = result.scalar_one_or_none()

    if medicine is None:
        raise HTTPException(
            status_code=404,
            detail="Medicine not found"
        )

    if medicine.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only update medicines from your own hospital"
        )

    update_data = medicine_data.model_dump(
        exclude_unset=True
    )

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No update data provided"
        )

    # Validate explicitly supplied nullable fields.
    for field in ["medicine_name", "unit"]:
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"{field} cannot be null"
            )

    if "medicine_name" in update_data:
        update_data["medicine_name"] = update_data["medicine_name"].strip()

        if not update_data["medicine_name"]:
            raise HTTPException(
                status_code=422,
                detail="Medicine name cannot be empty"
            )

    if "unit" in update_data:
        update_data["unit"] = update_data["unit"].strip()

        if not update_data["unit"]:
            raise HTTPException(
                status_code=422,
                detail="Unit cannot be empty"
            )

    try:
        for field, value in update_data.items():
            setattr(medicine, field, value)

        await db.commit()
        await db.refresh(medicine)

        return medicine

    except Exception:
        await db.rollback()
        raise


# ============================================================
# DELETE MEDICINE - SOFT DELETE
# ============================================================

@router.delete(
    "/{medicine_id}"
)
async def delete_medicine(
    medicine_id: int,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    validate_active_user(current_user)

    if current_user.role_id not in [2, 7]:
        raise HTTPException(
            status_code=403,
            detail="Only Hospital Admin or Pharmacist can delete medicines"
        )

    validate_hospital_user(current_user)

    result = await db.execute(
        select(Medicine).where(
            Medicine.id == medicine_id,
            Medicine.is_active == True
        )
    )

    medicine = result.scalar_one_or_none()

    if medicine is None:
        raise HTTPException(
            status_code=404,
            detail="Medicine not found"
        )

    if medicine.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only delete medicines from your own hospital"
        )

    if medicine.quantity > 0:
        raise HTTPException(
            status_code=400,
            detail="Cannot deactivate medicine while stock is available. Clear or transfer the stock first."
        )

    try:
        medicine.is_active = False

        await db.commit()

        return {
            "message": "Medicine deactivated successfully"
        }

    except Exception:
        await db.rollback()
        raise
