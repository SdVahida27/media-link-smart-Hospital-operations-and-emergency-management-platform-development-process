
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.core.auth import get_current_user
from app.core.database import DBSessionDep

from app.models.medicine import Medicine
from app.models.medicine_stock_transaction import MedicineStockTransaction
from app.models.notification import Notification
from app.models.pharmacist import Pharmacist
from app.models.user import User

from app.schema.medicine_stock_transaction import (
    MedicineStockTransactionCreate,
    MedicineStockTransactionResponse,
)


router = APIRouter(
    prefix="/api/medicine-stock",
    tags=["Medicine Stock"],
)


# ============================================================
# COMMON VALIDATION
# ============================================================

async def validate_stock_user(
    db,
    current_user: User,
):
    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot manage medicine stock"
        )

    if current_user.role_id not in [2, 7]:
        raise HTTPException(
            status_code=403,
            detail="Only Hospital Admin or Pharmacist can manage medicine stock"
        )

    if current_user.hospital_id is None:
        raise HTTPException(
            status_code=403,
            detail="You are not assigned to a hospital"
        )

    if current_user.role_id == 7:
        pharmacist_result = await db.execute(
            select(Pharmacist).where(
                Pharmacist.user_id == current_user.id,
                Pharmacist.is_active == True
            )
        )

        pharmacist = pharmacist_result.scalar_one_or_none()

        if pharmacist is None:
            raise HTTPException(
                status_code=403,
                detail="Active Pharmacist profile not found"
            )


# ============================================================
# CREATE AUTOMATIC LOW-STOCK NOTIFICATIONS
# ============================================================

async def create_low_stock_notifications(
    db,
    medicine: Medicine,
):
    # Get active Hospital Admins from the same hospital.
    admin_result = await db.execute(
        select(User.id).where(
            User.role_id == 2,
            User.hospital_id == medicine.hospital_id,
            User.is_active == True
        )
    )

    admin_ids = admin_result.scalars().all()

    # Get active Pharmacists with active profiles
    # from the same hospital.
    pharmacist_result = await db.execute(
        select(User.id)
        .join(
            Pharmacist,
            Pharmacist.user_id == User.id
        )
        .where(
            User.role_id == 7,
            User.hospital_id == medicine.hospital_id,
            User.is_active == True,
            Pharmacist.is_active == True
        )
    )

    pharmacist_ids = pharmacist_result.scalars().all()

    # Combine recipients and avoid duplicate user IDs.
    recipient_ids = set(admin_ids) | set(pharmacist_ids)

    notifications = []

    for user_id in recipient_ids:
        notifications.append(
            Notification(
                user_id=user_id,
                hospital_id=medicine.hospital_id,
                medicine_id=medicine.id,
                title="Low Stock Alert",
                message=(
                    f"{medicine.medicine_name} is running low. "
                    f"Available quantity: {medicine.quantity}. "
                    f"Reorder level: {medicine.reorder_level}."
                ),
                is_read=False,
            )
        )

    if notifications:
        db.add_all(notifications)


# ============================================================
# STOCK IN / STOCK OUT
# ============================================================

@router.post(
    "/transaction",
    response_model=MedicineStockTransactionResponse
)
async def create_stock_transaction(
    transaction: MedicineStockTransactionCreate,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    await validate_stock_user(db, current_user)

    # --------------------------------------------------------
    # 1. Validate transaction type
    # --------------------------------------------------------

    transaction_type = transaction.transaction_type.strip().upper()

    if transaction_type not in ["IN", "OUT"]:
        raise HTTPException(
            status_code=400,
            detail="Transaction type must be IN or OUT"
        )

    # --------------------------------------------------------
    # 2. Validate quantity
    # --------------------------------------------------------

    if transaction.quantity <= 0:
        raise HTTPException(
            status_code=400,
            detail="Quantity must be greater than 0"
        )

    # --------------------------------------------------------
    # 3. Validate transaction date
    # --------------------------------------------------------

    if transaction.transaction_date > date.today():
        raise HTTPException(
            status_code=400,
            detail="Transaction date cannot be in the future"
        )

    # --------------------------------------------------------
    # 4. Get medicine with row lock
    # --------------------------------------------------------

    result = await db.execute(
        select(Medicine)
        .where(
            Medicine.id == transaction.medicine_id,
            Medicine.is_active == True,
            Medicine.hospital_id == current_user.hospital_id
        )
        .with_for_update()
    )

    medicine = result.scalar_one_or_none()

    if medicine is None:
        exists_result = await db.execute(
            select(Medicine.id).where(
                Medicine.id == transaction.medicine_id,
                Medicine.is_active == True
            )
        )

        if exists_result.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=403,
                detail="You can only manage medicines from your own hospital"
            )

        raise HTTPException(
            status_code=404,
            detail="Medicine not found"
        )

    # --------------------------------------------------------
    # 5. Save previous stock and calculate new stock
    # --------------------------------------------------------

    previous_quantity = medicine.quantity

    if transaction_type == "OUT":

        if transaction.quantity > medicine.quantity:
            raise HTTPException(
                status_code=400,
                detail="Insufficient stock"
            )

        medicine.quantity -= transaction.quantity

    else:
        medicine.quantity += transaction.quantity

    # --------------------------------------------------------
    # 6. Create stock transaction record
    # --------------------------------------------------------

    new_transaction = MedicineStockTransaction(
        medicine_id=medicine.id,
        transaction_type=transaction_type,
        quantity=transaction.quantity,
        reason=transaction.reason,
        transaction_date=transaction.transaction_date,
        performed_by=current_user.id,
        is_active=True,
    )

    db.add(new_transaction)

    # --------------------------------------------------------
    # 7. Create notification only when stock crosses
    #    from above reorder level to at/below reorder level.
    # --------------------------------------------------------

    try:
        if (
            transaction_type == "OUT"
            and previous_quantity > medicine.reorder_level
            and medicine.quantity <= medicine.reorder_level
        ):
            await create_low_stock_notifications(
                db=db,
                medicine=medicine,
            )

        # Stock update, transaction and notifications
        # are committed together.
        await db.commit()

        await db.refresh(new_transaction)

        return new_transaction

    except Exception:
        await db.rollback()
        raise


# ============================================================
# GET STOCK TRANSACTION HISTORY
# ============================================================

@router.get(
    "/{medicine_id}",
    response_model=list[MedicineStockTransactionResponse]
)
async def get_stock_transactions(
    medicine_id: int,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    await validate_stock_user(db, current_user)

    # --------------------------------------------------------
    # 1. Verify medicine belongs to current hospital
    # --------------------------------------------------------

    medicine_result = await db.execute(
        select(Medicine).where(
            Medicine.id == medicine_id,
            Medicine.is_active == True,
            Medicine.hospital_id == current_user.hospital_id
        )
    )

    medicine = medicine_result.scalar_one_or_none()

    if medicine is None:

        exists_result = await db.execute(
            select(Medicine.id).where(
                Medicine.id == medicine_id,
                Medicine.is_active == True
            )
        )

        if exists_result.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=403,
                detail="You can only view stock history from your own hospital"
            )

        raise HTTPException(
            status_code=404,
            detail="Medicine not found"
        )

    # --------------------------------------------------------
    # 2. Get transaction history
    # --------------------------------------------------------

    result = await db.execute(
        select(MedicineStockTransaction)
        .where(
            MedicineStockTransaction.medicine_id == medicine_id,
            MedicineStockTransaction.is_active == True
        )
        .order_by(
            MedicineStockTransaction.id.desc()
        )
    )

    return result.scalars().all()
