
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.auth import (
    get_current_user,
    require_doctor,
    require_medical_record_viewer,
    require_doctor_or_hospital_admin,
)
from app.core.database import DBSessionDep

from app.models.medical_record import MedicalRecord
from app.models.doctor import Doctor
from app.models.appointment import Appointment
from app.models.user import User

from app.schema.medical_record import (
    MedicalRecordCreate,
    MedicalRecordUpdate,
    MedicalRecordResponse,
)

router = APIRouter(
    prefix="/api/medical-records",
    tags=["Medical Records"],
)


# ============================================================
# CREATE MEDICAL RECORD
# Doctor only
# Only for own active, completed appointments
# ============================================================

@router.post("/", response_model=MedicalRecordResponse)
async def create_medical_record(
    record: MedicalRecordCreate,
    db: DBSessionDep,
    current_user: User = Depends(require_doctor),
):

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot create medical records"
        )

    # Get active doctor profile
    doctor_result = await db.execute(
        select(Doctor).where(
            Doctor.user_id == current_user.id,
            Doctor.is_active == True
        )
    )
    doctor = doctor_result.scalar_one_or_none()

    if doctor is None:
        raise HTTPException(
            status_code=404,
            detail="Active doctor profile not found"
        )

    if record.doctor_id != doctor.id:
        raise HTTPException(
            status_code=403,
            detail="You can only create medical records for yourself"
        )

    # Get appointment
    appointment_result = await db.execute(
        select(Appointment).where(
            Appointment.id == record.appointment_id
        )
    )
    appointment = appointment_result.scalar_one_or_none()

    if appointment is None:
        raise HTTPException(
            status_code=404,
            detail="Appointment not found"
        )

    if not appointment.is_active:
        raise HTTPException(
            status_code=400,
            detail="Cannot create a medical record for an inactive appointment"
        )

    if appointment.status != "Completed":
        raise HTTPException(
            status_code=400,
            detail="Medical records can only be created for completed appointments"
        )

    if appointment.doctor_id != doctor.id:
        raise HTTPException(
            status_code=403,
            detail="You can only create records for your own appointments"
        )

    if appointment.patient_id != record.patient_id:
        raise HTTPException(
            status_code=400,
            detail="Patient does not belong to this appointment"
        )

    # Verify patient account
    patient_result = await db.execute(
        select(User).where(
            User.id == appointment.patient_id,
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

    # Verify doctor and patient belong to same hospital
    if (
        current_user.hospital_id is None
        or patient.hospital_id != current_user.hospital_id
    ):
        raise HTTPException(
            status_code=403,
            detail="Patient and doctor must belong to the same hospital"
        )

    # Prevent duplicate medical records
    existing_result = await db.execute(
        select(MedicalRecord).where(
            MedicalRecord.appointment_id == appointment.id
        )
    )
    existing_record = existing_result.scalar_one_or_none()

    if existing_record is not None:
        raise HTTPException(
            status_code=409,
            detail="A medical record already exists for this appointment"
        )

    new_record = MedicalRecord(
        appointment_id=appointment.id,
        patient_id=patient.id,
        doctor_id=doctor.id,
        symptoms=record.symptoms,
        diagnosis=record.diagnosis,
        treatment=record.treatment,
        notes=record.notes,
    )

    try:
        db.add(new_record)
        await db.commit()
        await db.refresh(new_record)

    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A medical record could not be created because of a database constraint"
        )

    return new_record


# ============================================================
# GET ALL MEDICAL RECORDS
# Super Admin -> All hospitals
# Hospital Admin / Nurse -> Own hospital
# Doctor -> Own records
# Only active records
# ============================================================

@router.get("/", response_model=list[MedicalRecordResponse])
async def get_all_medical_records(
    db: DBSessionDep,
    current_user: User = Depends(require_medical_record_viewer),
):

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot access medical records"
        )

    if current_user.role_id == 1:

        result = await db.execute(
            select(MedicalRecord).where(
                MedicalRecord.is_active == True
            )
        )

    elif current_user.role_id == 3:

        doctor_result = await db.execute(
            select(Doctor).where(
                Doctor.user_id == current_user.id,
                Doctor.is_active == True
            )
        )
        doctor = doctor_result.scalar_one_or_none()

        if doctor is None:
            raise HTTPException(
                status_code=404,
                detail="Active doctor profile not found"
            )

        result = await db.execute(
            select(MedicalRecord).where(
                MedicalRecord.doctor_id == doctor.id,
                MedicalRecord.is_active == True
            )
        )

    else:

        if current_user.hospital_id is None:
            raise HTTPException(
                status_code=403,
                detail="Hospital assignment not found"
            )

        result = await db.execute(
            select(MedicalRecord)
            .join(
                Doctor,
                MedicalRecord.doctor_id == Doctor.id
            )
            .join(
                User,
                Doctor.user_id == User.id
            )
            .where(
                User.hospital_id == current_user.hospital_id,
                MedicalRecord.is_active == True
            )
        )

    return result.scalars().all()


# ============================================================
# GET MEDICAL RECORD BY ID
# Super Admin -> Any hospital
# Hospital Admin / Nurse -> Own hospital
# Doctor -> Own records
# Patient -> Own records
# Only active records
# ============================================================

@router.get("/{record_id}", response_model=MedicalRecordResponse)
async def get_medical_record(
    record_id: int,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot access medical records"
        )

    result = await db.execute(
        select(MedicalRecord).where(
            MedicalRecord.id == record_id,
            MedicalRecord.is_active == True
        )
    )
    record = result.scalar_one_or_none()

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Active medical record not found"
        )

    if current_user.role_id == 1:
        return record

    # Patient
    if current_user.role_id == 8:

        if record.patient_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="You can only access your own medical records"
            )

        return record

    # Get associated doctor
    doctor_result = await db.execute(
        select(Doctor).where(
            Doctor.id == record.doctor_id
        )
    )
    doctor = doctor_result.scalar_one_or_none()

    if doctor is None:
        raise HTTPException(
            status_code=404,
            detail="Doctor not found"
        )

    doctor_user_result = await db.execute(
        select(User).where(
            User.id == doctor.user_id
        )
    )
    doctor_user = doctor_user_result.scalar_one_or_none()

    if doctor_user is None:
        raise HTTPException(
            status_code=404,
            detail="Doctor user not found"
        )

    # Doctor
    if current_user.role_id == 3:

        current_doctor_result = await db.execute(
            select(Doctor).where(
                Doctor.user_id == current_user.id,
                Doctor.is_active == True
            )
        )
        current_doctor = current_doctor_result.scalar_one_or_none()

        if current_doctor is None:
            raise HTTPException(
                status_code=404,
                detail="Active doctor profile not found"
            )

        if record.doctor_id != current_doctor.id:
            raise HTTPException(
                status_code=403,
                detail="You can only access your own medical records"
            )

        return record

    # Hospital Admin / Nurse
    if current_user.role_id in [2, 4]:

        if current_user.hospital_id is None:
            raise HTTPException(
                status_code=403,
                detail="Hospital assignment not found"
            )

        if doctor_user.hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=403,
                detail="You can only access records from your hospital"
            )

        return record

    raise HTTPException(
        status_code=403,
        detail="You are not authorized to access this medical record"
    )


# ============================================================
# UPDATE MEDICAL RECORD
# Doctor only
# Only own active records
# ============================================================

@router.put("/{record_id}", response_model=MedicalRecordResponse)
async def update_medical_record(
    record_id: int,
    record: MedicalRecordUpdate,
    db: DBSessionDep,
    current_user: User = Depends(require_doctor),
):

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot update medical records"
        )

    doctor_result = await db.execute(
        select(Doctor).where(
            Doctor.user_id == current_user.id,
            Doctor.is_active == True
        )
    )
    doctor = doctor_result.scalar_one_or_none()

    if doctor is None:
        raise HTTPException(
            status_code=404,
            detail="Active doctor profile not found"
        )

    result = await db.execute(
        select(MedicalRecord).where(
            MedicalRecord.id == record_id,
            MedicalRecord.is_active == True
        )
    )
    db_record = result.scalar_one_or_none()

    if db_record is None:
        raise HTTPException(
            status_code=404,
            detail="Active medical record not found"
        )

    if db_record.doctor_id != doctor.id:
        raise HTTPException(
            status_code=403,
            detail="You can only update your own medical records"
        )

    update_data = record.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No update fields provided"
        )

    for key, value in update_data.items():
        setattr(db_record, key, value)
    try:
        await db.commit()
        await db.refresh(db_record)

    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Medical record update failed due to a database constraint"
        )

    except Exception:
        await db.rollback()
        raise

    return db_record



# ============================================================
# DELETE MEDICAL RECORD
# Doctor -> Own records
# Hospital Admin -> Own hospital
# Soft delete only
# ============================================================

@router.delete("/{record_id}")
async def delete_medical_record(
    record_id: int,
    db: DBSessionDep,
    current_user: User = Depends(
        require_doctor_or_hospital_admin
    ),
):

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot delete medical records"
        )

    result = await db.execute(
        select(MedicalRecord).where(
            MedicalRecord.id == record_id,
            MedicalRecord.is_active == True
        )
    )
    db_record = result.scalar_one_or_none()

    if db_record is None:
        raise HTTPException(
            status_code=404,
            detail="Active medical record not found"
        )

    doctor_result = await db.execute(
        select(Doctor).where(
            Doctor.id == db_record.doctor_id
        )
    )
    doctor = doctor_result.scalar_one_or_none()

    if doctor is None:
        raise HTTPException(
            status_code=404,
            detail="Doctor not found"
        )

    # Hospital Admin
    if current_user.role_id == 2:

        doctor_user_result = await db.execute(
            select(User).where(
                User.id == doctor.user_id
            )
        )
        doctor_user = doctor_user_result.scalar_one_or_none()

        if doctor_user is None:
            raise HTTPException(
                status_code=404,
                detail="Doctor user not found"
            )

        if (
            current_user.hospital_id is None
            or doctor_user.hospital_id != current_user.hospital_id
        ):
            raise HTTPException(
                status_code=403,
                detail="You can only delete records from your hospital"
            )

    # Doctor
    elif current_user.role_id == 3:

        current_doctor_result = await db.execute(
            select(Doctor).where(
                Doctor.user_id == current_user.id,
                Doctor.is_active == True
            )
        )
        current_doctor = current_doctor_result.scalar_one_or_none()

        if current_doctor is None:
            raise HTTPException(
                status_code=404,
                detail="Active doctor profile not found"
            )

        if db_record.doctor_id != current_doctor.id:
            raise HTTPException(
                status_code=403,
                detail="You can only delete your own medical records"
            )

    # Soft delete for BOTH Doctor and Hospital Admin
    db_record.is_active = False

    try:
        await db.commit()

    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Medical record deletion failed due to a database constraint"
        )

    except Exception:
        await db.rollback()
        raise

    return {
        "message": "Medical Record deleted successfully"
    }
