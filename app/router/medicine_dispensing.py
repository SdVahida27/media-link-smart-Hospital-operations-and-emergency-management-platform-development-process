
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func

from app.core.auth import get_current_user
from app.core.database import DBSessionDep

from app.models.user import User
from app.models.medicine import Medicine
from app.models.prescription import Prescription
from app.models.medical_record import MedicalRecord
from app.models.medicine_dispensing import MedicineDispensing
from app.models.medicine_stock_transaction import MedicineStockTransaction
from app.models.pharmacist import Pharmacist

from app.schema.medicine_dispensing import (
    MedicineDispensingCreate,
    MedicineDispensingResponse,
)


router = APIRouter(
    prefix="/api/medicine-dispensing",
    tags=["Medicine Dispensing"],
)


# ============================================================
# COMMON VALIDATION
# ============================================================

async def validate_dispensing_user(db, current_user: User):

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot dispense medicine"
        )

    if current_user.role_id not in [2, 7]:
        raise HTTPException(
            status_code=403,
            detail="Only Hospital Admin or Pharmacist can dispense medicine"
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
# DISPENSE MEDICINE
# ============================================================

@router.post(
    "/",
    response_model=MedicineDispensingResponse
)
async def dispense_medicine(
    dispensing: MedicineDispensingCreate,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    await validate_dispensing_user(db, current_user)

    # --------------------------------------------------------
    # 1. Validate quantity
    # --------------------------------------------------------

    if dispensing.quantity <= 0:
        raise HTTPException(
            status_code=400,
            detail="Quantity must be greater than 0"
        )

    # --------------------------------------------------------
    # 2. Validate dispensing date
    # --------------------------------------------------------

    if dispensing.dispensed_date > date.today():
        raise HTTPException(
            status_code=400,
            detail="Dispensing date cannot be in the future"
        )

    # --------------------------------------------------------
    # 3. Get and lock prescription
    # --------------------------------------------------------

    prescription_result = await db.execute(
        select(Prescription)
        .where(
            Prescription.id == dispensing.prescription_id,
            Prescription.is_active == True
        )
        .with_for_update()
    )

    prescription = prescription_result.scalar_one_or_none()

    if prescription is None:
        raise HTTPException(
            status_code=404,
            detail="Prescription not found"
        )


    # --------------------------------------------------------
    # 3A. Validate prescribed quantity and remaining quantity
    # --------------------------------------------------------

    if prescription.prescribed_quantity is None:
        raise HTTPException(
            status_code=409,
            detail="Prescribed quantity is unknown. Contact the doctor before dispensing."
        )

    dispensed_result = await db.execute(
        select(
            func.coalesce(func.sum(MedicineDispensing.quantity), 0)
        ).where(
            MedicineDispensing.prescription_id == prescription.id,
            MedicineDispensing.is_active.is_(True),
        )
    )

    total_already_dispensed = dispensed_result.scalar_one()
    remaining_quantity = (
        prescription.prescribed_quantity - total_already_dispensed
    )

    if dispensing.quantity > remaining_quantity:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Requested quantity exceeds remaining prescribed quantity "
                f"({remaining_quantity})"
            )
        )

    # --------------------------------------------------------
    # 4. Get medical record
    # --------------------------------------------------------

    medical_record_result = await db.execute(
        select(MedicalRecord).where(
            MedicalRecord.id == prescription.medical_record_id,
            MedicalRecord.is_active == True
        )
    )

    medical_record = medical_record_result.scalar_one_or_none()

    if medical_record is None:
        raise HTTPException(
            status_code=404,
            detail="Medical record not found"
        )

    # --------------------------------------------------------
    # 5. Get patient
    # --------------------------------------------------------

    patient_result = await db.execute(
        select(User).where(
            User.id == medical_record.patient_id,
            User.is_active == True,
            User.role_id == 8
        )
    )

    patient = patient_result.scalar_one_or_none()

    if patient is None:
        raise HTTPException(
            status_code=404,
            detail="Active patient not found"
        )

    # --------------------------------------------------------
    # 6. Validate patient hospital
    # --------------------------------------------------------

    if patient.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only dispense medicine to patients from your own hospital"
        )

    # --------------------------------------------------------
    # 7. Get medicine with row lock
    # --------------------------------------------------------

    medicine_result = await db.execute(
        select(Medicine)
        .where(
            Medicine.id == dispensing.medicine_id,
            Medicine.is_active == True,
            Medicine.hospital_id == current_user.hospital_id
        )
        .with_for_update()
    )

    medicine = medicine_result.scalar_one_or_none()

    if medicine is None:

        exists_result = await db.execute(
            select(Medicine.id).where(
                Medicine.id == dispensing.medicine_id,
                Medicine.is_active == True
            )
        )

        if exists_result.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=403,
                detail="You can only dispense medicines from your own hospital"
            )

        raise HTTPException(
            status_code=404,
            detail="Medicine not found"
        )

    # --------------------------------------------------------
    # 8. Validate prescription medicine
    # --------------------------------------------------------

    if (
        prescription.medicine_name.strip().casefold()
        != medicine.medicine_name.strip().casefold()
    ):
        raise HTTPException(
            status_code=400,
            detail="Medicine does not match prescription"
        )

    # --------------------------------------------------------
    # 9. Validate stock
    # --------------------------------------------------------

    if dispensing.quantity > medicine.quantity:
        raise HTTPException(
            status_code=400,
            detail="Insufficient medicine stock"
        )

    # --------------------------------------------------------
    # 10. Deduct stock and create records atomically
    # --------------------------------------------------------

    try:

        medicine.quantity -= dispensing.quantity

        new_dispensing = MedicineDispensing(
            prescription_id=prescription.id,
            patient_id=patient.id,
            medicine_id=medicine.id,
            quantity=dispensing.quantity,
            dispensed_by=current_user.id,
            dispensed_date=dispensing.dispensed_date,
            status="DISPENSED",
            remarks=dispensing.remarks,
            is_active=True,
        )

        db.add(new_dispensing)

        # Obtain dispensing ID before creating audit record.
        await db.flush()

        stock_transaction = MedicineStockTransaction(
            medicine_id=medicine.id,
            transaction_type="OUT",
            quantity=dispensing.quantity,
            reason=(
                f"Medicine dispensed against prescription "
                f"#{prescription.id}; dispensing record "
                f"#{new_dispensing.id}"
            ),
            transaction_date=dispensing.dispensed_date,
            performed_by=current_user.id,
            is_active=True,
        )

        db.add(stock_transaction)

        await db.commit()
        await db.refresh(new_dispensing)

        return new_dispensing

    except Exception:
        await db.rollback()
        raise


# ============================================================
# GET DISPENSING HISTORY
# ============================================================

@router.get(
    "/",
    response_model=list[MedicineDispensingResponse]
)
async def get_dispensing_history(
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    # --------------------------------------------------------
    # 1. Validate user
    # --------------------------------------------------------

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot view dispensing history"
        )

    if current_user.role_id not in [1, 2, 7]:
        raise HTTPException(
            status_code=403,
            detail="Only Super Admin, Hospital Admin or Pharmacist can view dispensing history"
        )

    if current_user.role_id in [2, 7]:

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

    # --------------------------------------------------------
    # 2. Super Admin - all hospitals
    # --------------------------------------------------------

    if current_user.role_id == 1:

        result = await db.execute(
            select(MedicineDispensing)
            .where(
                MedicineDispensing.is_active == True
            )
            .order_by(
                MedicineDispensing.id.desc()
            )
        )

        return result.scalars().all()

    # --------------------------------------------------------
    # 3. Hospital Admin / Pharmacist - own hospital
    # --------------------------------------------------------

    result = await db.execute(
        select(MedicineDispensing)
        .join(
            Medicine,
            Medicine.id == MedicineDispensing.medicine_id
        )
        .where(
            MedicineDispensing.is_active == True,
            Medicine.hospital_id == current_user.hospital_id
        )
        .order_by(
            MedicineDispensing.id.desc()
        )
    )

    return result.scalars().all()
