
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func

from app.core.auth import get_current_user
from app.core.database import DBSessionDep

from app.models.user import User
from app.models.medicine import Medicine
from app.models.pharmacist import Pharmacist
from app.models.medicine_reorder_request import MedicineReorderRequest
from app.models.medicine_reorder_receipt import MedicineReorderReceipt
from app.models.medicine_stock_transaction import MedicineStockTransaction

from app.schema.medicine_reorder_request import (
    MedicineReorderRequestCreate,
    MedicineReorderRequestResponse,
    MedicineReorderStatusUpdate,
)

from app.schema.medicine_reorder_receipt import (
    MedicineReorderReceiptCreate,
    MedicineReorderReceiptResponse,
)


router = APIRouter(
    prefix="/api/medicine-reorder",
    tags=["Medicine Reorder"],
)


# ============================================================
# COMMON VALIDATION
# ============================================================

async def validate_reorder_user(db, current_user: User):

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot manage reorder requests"
        )

    if current_user.role_id not in [2, 7]:
        raise HTTPException(
            status_code=403,
            detail="Only Hospital Admin or Pharmacist can manage reorder requests"
        )

    if current_user.hospital_id is None:
        raise HTTPException(
            status_code=403,
            detail="You are not assigned to a hospital"
        )

    if current_user.role_id == 7:

        result = await db.execute(
            select(Pharmacist).where(
                Pharmacist.user_id == current_user.id,
                Pharmacist.is_active == True
            )
        )

        pharmacist = result.scalar_one_or_none()

        if pharmacist is None:
            raise HTTPException(
                status_code=403,
                detail="Active Pharmacist profile not found"
            )


# ============================================================
# CREATE REORDER REQUEST
# ============================================================

@router.post(
    "/",
    response_model=MedicineReorderRequestResponse
)
async def create_reorder_request(
    request: MedicineReorderRequestCreate,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    await validate_reorder_user(db, current_user)

    if request.requested_quantity <= 0:
        raise HTTPException(
            status_code=400,
            detail="Requested quantity must be greater than 0"
        )

    if request.requested_date > date.today():
        raise HTTPException(
            status_code=400,
            detail="Requested date cannot be in the future"
        )

    result = await db.execute(
        select(Medicine).where(
            Medicine.id == request.medicine_id,
            Medicine.is_active == True,
            Medicine.hospital_id == current_user.hospital_id
        )
    )

    medicine = result.scalar_one_or_none()

    if medicine is None:
        raise HTTPException(
            status_code=404,
            detail="Medicine not found in your hospital"
        )

    if medicine.quantity > medicine.reorder_level:
        raise HTTPException(
            status_code=400,
            detail="Medicine stock is not currently below the reorder level"
        )

    new_request = MedicineReorderRequest(
        medicine_id=medicine.id,
        requested_quantity=request.requested_quantity,
        reason=request.reason,
        status="PENDING",
        requested_by=current_user.id,
        requested_date=request.requested_date,
        is_active=True,
    )

    try:
        db.add(new_request)
        await db.commit()
        await db.refresh(new_request)

        return new_request

    except Exception:
        await db.rollback()
        raise


# ============================================================
# GET REORDER REQUESTS
# ============================================================

@router.get(
    "/",
    response_model=list[MedicineReorderRequestResponse]
)
async def get_reorder_requests(
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot view reorder requests"
        )

    if current_user.role_id == 1:

        result = await db.execute(
            select(MedicineReorderRequest)
            .where(
                MedicineReorderRequest.is_active == True
            )
            .order_by(MedicineReorderRequest.id.desc())
        )

        return result.scalars().all()

    if current_user.role_id in [2, 7]:

        await validate_reorder_user(db, current_user)

        result = await db.execute(
            select(MedicineReorderRequest)
            .join(
                Medicine,
                Medicine.id == MedicineReorderRequest.medicine_id
            )
            .where(
                MedicineReorderRequest.is_active == True,
                Medicine.hospital_id == current_user.hospital_id
            )
            .order_by(MedicineReorderRequest.id.desc())
        )

        return result.scalars().all()

    raise HTTPException(
        status_code=403,
        detail="You are not allowed to view reorder requests"
    )


# ============================================================
# APPROVE / REJECT REORDER REQUEST
# ============================================================

@router.patch(
    "/{request_id}/status",
    response_model=MedicineReorderRequestResponse
)
async def update_reorder_status(
    request_id: int,
    status_data: MedicineReorderStatusUpdate,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot update reorder requests"
        )

    if current_user.role_id != 2:
        raise HTTPException(
            status_code=403,
            detail="Only Hospital Admin can approve or reject reorder requests"
        )

    if current_user.hospital_id is None:
        raise HTTPException(
            status_code=403,
            detail="You are not assigned to a hospital"
        )

    new_status = status_data.status.strip().upper()

    if new_status not in ["APPROVED", "REJECTED"]:
        raise HTTPException(
            status_code=400,
            detail="Status must be APPROVED or REJECTED"
        )

    result = await db.execute(
        select(MedicineReorderRequest)
        .join(
            Medicine,
            Medicine.id == MedicineReorderRequest.medicine_id
        )
        .where(
            MedicineReorderRequest.id == request_id,
            MedicineReorderRequest.is_active == True,
            Medicine.hospital_id == current_user.hospital_id
        )
        .with_for_update()
    )

    reorder_request = result.scalar_one_or_none()

    if reorder_request is None:
        raise HTTPException(
            status_code=404,
            detail="Reorder request not found"
        )

    if reorder_request.status != "PENDING":
        raise HTTPException(
            status_code=400,
            detail="Only PENDING requests can be approved or rejected"
        )

    reorder_request.status = new_status

    if new_status == "APPROVED":
        reorder_request.approved_by = current_user.id
        reorder_request.approved_date = date.today()

    try:
        await db.commit()
        await db.refresh(reorder_request)

        return reorder_request

    except Exception:
        await db.rollback()
        raise


# ============================================================
# RECEIVE SUPPLIER DELIVERY
# ============================================================

@router.post(
    "/{request_id}/receive",
    response_model=MedicineReorderReceiptResponse
)
async def receive_reorder_delivery(
    request_id: int,
    receipt_data: MedicineReorderReceiptCreate,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    # Only an active Pharmacist can record supplier deliveries.
    if current_user.role_id != 7:
        raise HTTPException(
            status_code=403,
            detail="Only Pharmacist can record supplier deliveries"
        )

    await validate_reorder_user(db, current_user)

    if receipt_data.quantity_received <= 0:
        raise HTTPException(
            status_code=400,
            detail="Received quantity must be greater than 0"
        )

    if receipt_data.received_date > date.today():
        raise HTTPException(
            status_code=400,
            detail="Received date cannot be in the future"
        )

    try:
        # 1. Lock reorder request.
        request_result = await db.execute(
            select(MedicineReorderRequest)
            .join(
                Medicine,
                Medicine.id == MedicineReorderRequest.medicine_id
            )
            .where(
                MedicineReorderRequest.id == request_id,
                MedicineReorderRequest.is_active == True,
                Medicine.hospital_id == current_user.hospital_id
            )
            .with_for_update()
        )

        reorder_request = request_result.scalar_one_or_none()

        if reorder_request is None:
            raise HTTPException(
                status_code=404,
                detail="Reorder request not found"
            )

        if reorder_request.status not in [
            "APPROVED",
            "PARTIALLY_RECEIVED"
        ]:
            raise HTTPException(
                status_code=400,
                detail="Only APPROVED or PARTIALLY_RECEIVED requests can receive deliveries"
            )

        # 2. Lock medicine row.
        medicine_result = await db.execute(
            select(Medicine)
            .where(
                Medicine.id == reorder_request.medicine_id,
                Medicine.is_active == True,
                Medicine.hospital_id == current_user.hospital_id
            )
            .with_for_update()
        )

        medicine = medicine_result.scalar_one_or_none()

        if medicine is None:
            raise HTTPException(
                status_code=404,
                detail="Active medicine not found"
            )

        # 3. Calculate previously received quantity.
        received_result = await db.execute(
            select(
                func.coalesce(
                    func.sum(MedicineReorderReceipt.quantity_received),
                    0
                )
            ).where(
                MedicineReorderReceipt.reorder_request_id == request_id
            )
        )

        previously_received = received_result.scalar_one()

        remaining_quantity = (
            reorder_request.requested_quantity - previously_received
        )

        if receipt_data.quantity_received > remaining_quantity:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Delivery exceeds remaining quantity. "
                    f"Remaining quantity: {remaining_quantity}"
                )
            )

        # 4. Increase stock.
        medicine.quantity += receipt_data.quantity_received

        # 5. Create IN stock transaction.
        stock_transaction = MedicineStockTransaction(
            medicine_id=medicine.id,
            transaction_type="IN",
            quantity=receipt_data.quantity_received,
            reason=f"Supplier delivery against reorder request #{request_id}",
            transaction_date=receipt_data.received_date,
            performed_by=current_user.id,
            is_active=True,
        )

        db.add(stock_transaction)

        # Generate transaction ID.
        await db.flush()

        # 6. Create receipt history.
        new_receipt = MedicineReorderReceipt(
            reorder_request_id=request_id,
            quantity_received=receipt_data.quantity_received,
            received_date=receipt_data.received_date,
            received_by=current_user.id,
            stock_transaction_id=stock_transaction.id,
            remarks=receipt_data.remarks,
        )

        db.add(new_receipt)

        # 7. Update request status.
        total_received = (
            previously_received + receipt_data.quantity_received
        )

        if total_received == reorder_request.requested_quantity:
            reorder_request.status = "RECEIVED"
        else:
            reorder_request.status = "PARTIALLY_RECEIVED"

        # 8. Commit everything atomically.
        await db.commit()
        await db.refresh(new_receipt)

        return new_receipt

    except HTTPException:
        await db.rollback()
        raise

    except Exception:
        await db.rollback()
        raise
