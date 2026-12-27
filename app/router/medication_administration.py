
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.core.auth import (
    require_nurse,
    require_medical_record_viewer,
)
from app.core.database import DBSessionDep

from app.models.user import User
from app.models.nurse import Nurse
from app.models.doctor import Doctor
from app.models.admission import Admission
from app.models.bed import Bed
from app.models.room import Room
from app.models.prescription import Prescription
from app.models.medical_record import MedicalRecord
from app.models.medicine import Medicine
from app.models.medicine_dispensing import MedicineDispensing
from app.models.medication_administration import MedicationAdministration

from app.schema.medication_administration import (
    MedicationAdministrationCreate,
    MedicationAdministrationResponse,
)


router = APIRouter(
    prefix="/api/medication-administrations",
    tags=["Medication Administration"],
)


# ============================================================
# ACTIVE NURSE
# ============================================================

async def get_active_nurse(
    db: DBSessionDep,
    current_user: User,
) -> Nurse:

    result = await db.execute(
        select(Nurse).where(
            Nurse.user_id == current_user.id,
            Nurse.is_active.is_(True),
        )
    )

    nurse = result.scalar_one_or_none()

    if nurse is None:
        raise HTTPException(
            status_code=403,
            detail="Active nurse profile not found",
        )

    return nurse


# ============================================================
# ACTIVE DOCTOR
# ============================================================

async def get_active_doctor(
    db: DBSessionDep,
    current_user: User,
) -> Doctor:

    result = await db.execute(
        select(Doctor).where(
            Doctor.user_id == current_user.id,
            Doctor.is_active.is_(True),
        )
    )

    doctor = result.scalar_one_or_none()

    if doctor is None:
        raise HTTPException(
            status_code=403,
            detail="Active doctor profile not found",
        )

    return doctor


# ============================================================
# CREATE MEDICATION ADMINISTRATION
# ============================================================

@router.post(
    "/",
    response_model=MedicationAdministrationResponse,
    status_code=201,
)
async def create_medication_administration(
    request: MedicationAdministrationCreate,
    db: DBSessionDep,
    current_user: User = Depends(require_nurse),
):

    # 1. Nurse validation
    nurse = await get_active_nurse(db, current_user)

    if current_user.is_active is not True:
        raise HTTPException(
            status_code=403,
            detail="Inactive user cannot record medication administration",
        )

    if current_user.hospital_id is None:
        raise HTTPException(
            status_code=403,
            detail="Nurse is not assigned to a hospital",
        )

    # 2. Validate patient admission and hospital
    admission_result = await db.execute(
        select(Admission)
        .join(Bed, Admission.bed_id == Bed.id)
        .join(Room, Bed.room_id == Room.id)
        .where(
            Admission.id == request.admission_id,
            Admission.is_active.is_(True),
            Admission.status == "ADMITTED",
            Bed.is_active.is_(True),
            Room.is_active.is_(True),
            Room.hospital_id == current_user.hospital_id,
        )
    )

    admission = admission_result.scalar_one_or_none()

    if admission is None:
        raise HTTPException(
            status_code=404,
            detail="Active admission not found in your hospital",
        )

    if admission.patient_id <= 0:
        raise HTTPException(
            status_code=400,
            detail="Invalid admission patient",
        )

    # 3. Validate active patient
    patient_result = await db.execute(
        select(User).where(
            User.id == admission.patient_id,
            User.role_id == 8,
            User.is_active.is_(True),
            User.hospital_id == current_user.hospital_id,
        )
    )

    patient = patient_result.scalar_one_or_none()

    if patient is None:
        raise HTTPException(
            status_code=404,
            detail="Active patient not found",
        )

    # 4. Validate prescription and medical record
    prescription_result = await db.execute(
        select(Prescription, MedicalRecord)
        .join(
            MedicalRecord,
            Prescription.medical_record_id == MedicalRecord.id,
        )
        .where(
            Prescription.id == request.prescription_id,
            Prescription.is_active.is_(True),
            MedicalRecord.is_active.is_(True),
            MedicalRecord.patient_id == patient.id,
        )
    )

    prescription_row = prescription_result.first()

    if prescription_row is None:
        raise HTTPException(
            status_code=404,
            detail="Active prescription for this patient not found",
        )

    prescription, medical_record = prescription_row

    # 5. Validate dispensing record
    dispensing_result = await db.execute(
        select(MedicineDispensing, Medicine)
        .join(
            Medicine,
            MedicineDispensing.medicine_id == Medicine.id,
        )
        .where(
            MedicineDispensing.id == request.dispensing_id,
            MedicineDispensing.prescription_id == prescription.id,
            MedicineDispensing.patient_id == patient.id,
            MedicineDispensing.is_active.is_(True),
            MedicineDispensing.status == "DISPENSED",
            Medicine.is_active.is_(True),
            Medicine.hospital_id == current_user.hospital_id,
        )
    )

    dispensing_row = dispensing_result.first()

    if dispensing_row is None:
        raise HTTPException(
            status_code=404,
            detail="Valid dispensing record not found",
        )

    dispensing, medicine = dispensing_row

    # 6. Validate prescription medicine name
    if (
        prescription.medicine_name.strip().casefold()
        != medicine.medicine_name.strip().casefold()
    ):
        raise HTTPException(
            status_code=400,
            detail="Dispensed medicine does not match prescription",
        )

    # 7. Validate administration time
    now = datetime.now(timezone.utc)

    if (
        request.administered_at is not None
        and request.administered_at > now
    ):
        raise HTTPException(
            status_code=400,
            detail="Administered time cannot be in the future",
        )

    # 8. Create MAR record
    administration = MedicationAdministration(
        prescription_id=prescription.id,
        dispensing_id=dispensing.id,
        admission_id=admission.id,
        patient_id=patient.id,
        medicine_id=medicine.id,
        nurse_id=nurse.id,
        hospital_id=current_user.hospital_id,
        scheduled_at=request.scheduled_at,
        administered_at=request.administered_at,
        dose=request.dose,
        status=request.status,
        reason=request.reason,
        remarks=request.remarks,
    )

    db.add(administration)
    await db.commit()
    await db.refresh(administration)

    return administration


# ============================================================
# GET PATIENT MEDICATION ADMINISTRATION HISTORY
# ============================================================

@router.get(
    "/patient/{patient_user_id}",
    response_model=list[MedicationAdministrationResponse],
)
async def get_patient_medication_administrations(
    patient_user_id: int,
    db: DBSessionDep,
    current_user: User = Depends(require_medical_record_viewer),
):

    # 1. Validate patient
    patient_result = await db.execute(
        select(User).where(
            User.id == patient_user_id,
            User.role_id == 8,
            User.is_active.is_(True),
        )
    )

    patient = patient_result.scalar_one_or_none()

    if patient is None:
        raise HTTPException(
            status_code=404,
            detail="Active patient not found",
        )

    query = select(MedicationAdministration).where(
        MedicationAdministration.patient_id == patient.id,
        MedicationAdministration.is_active.is_(True),
    )

    # 2. Super Admin can view across hospitals
    if current_user.role_id == 1:
        pass

    else:
        if current_user.hospital_id is None:
            raise HTTPException(
                status_code=403,
                detail="Hospital assignment required",
            )

        if patient.hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=403,
                detail="Patient belongs to another hospital",
            )

        query = query.where(
            MedicationAdministration.hospital_id
            == current_user.hospital_id
        )

        # 3. Nurse must have an active profile
        if current_user.role_id == 4:
            await get_active_nurse(db, current_user)

        # 4. Doctor can view only own medical records
        elif current_user.role_id == 3:
            doctor = await get_active_doctor(db, current_user)

            query = (
                query
                .join(
                    Prescription,
                    MedicationAdministration.prescription_id
                    == Prescription.id,
                )
                .join(
                    MedicalRecord,
                    Prescription.medical_record_id
                    == MedicalRecord.id,
                )
                .where(
                    MedicalRecord.doctor_id == doctor.id,
                    MedicalRecord.is_active.is_(True),
                )
            )

    query = query.order_by(
        MedicationAdministration.scheduled_at.desc(),
        MedicationAdministration.id.desc(),
    )

    result = await db.execute(query)

    return result.scalars().all()
