from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.auth import get_current_user, require_doctor
from app.core.database import DBSessionDep

from app.models.discharge_summary import DischargeSummary
from app.models.admission import Admission
from app.models.medical_record import MedicalRecord
from app.models.doctor import Doctor
from app.models.bed import Bed
from app.models.room import Room
from app.models.user import User

from app.schema.discharge_summary import (
    DischargeSummaryCreate,
    DischargeSummaryResponse,
)

router = APIRouter(
    prefix="/api/discharge-summaries",
    tags=["Discharge Summaries"],
)


# ============================================================
# CREATE DISCHARGE SUMMARY
# Doctor only
# Own patient medical records only
# ============================================================

@router.post(
    "/",
    response_model=DischargeSummaryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_discharge_summary(
    summary_data: DischargeSummaryCreate,
    db: DBSessionDep,
    current_user: User = Depends(require_doctor),
):

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot create discharge summaries",
        )

    # Get active doctor profile
    doctor_result = await db.execute(
        select(Doctor).where(
            Doctor.user_id == current_user.id,
            Doctor.is_active == True,
        )
    )
    doctor = doctor_result.scalar_one_or_none()

    if doctor is None:
        raise HTTPException(
            status_code=404,
            detail="Active doctor profile not found",
        )

    if current_user.hospital_id is None:
        raise HTTPException(
            status_code=403,
            detail="Doctor hospital assignment not found",
        )

    # Get active admission and hospital through bed and room
    admission_result = await db.execute(
        select(Admission, Room.hospital_id)
        .join(Bed, Admission.bed_id == Bed.id)
        .join(Room, Bed.room_id == Room.id)
        .where(
            Admission.id == summary_data.admission_id,
            Admission.is_active == True,
        )
    )
    admission_row = admission_result.first()

    if admission_row is None:
        raise HTTPException(
            status_code=404,
            detail="Active admission not found",
        )

    admission, hospital_id = admission_row

    if admission.status != "ADMITTED":
        raise HTTPException(
            status_code=400,
            detail="Discharge summary can only be created for admitted patients",
        )

    if hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only create summaries for patients in your hospital",
        )

    # Verify active patient
    patient_result = await db.execute(
        select(User).where(
            User.id == admission.patient_id,
            User.is_active == True,
            User.role_id == 8,
        )
    )
    patient = patient_result.scalar_one_or_none()

    if patient is None:
        raise HTTPException(
            status_code=404,
            detail="Active patient not found",
        )

    if patient.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="Patient and doctor must belong to the same hospital",
        )

    # Verify doctor has a medical record for this patient
    medical_record_result = await db.execute(
        select(MedicalRecord).where(
            MedicalRecord.patient_id == patient.id,
            MedicalRecord.doctor_id == doctor.id,
            MedicalRecord.is_active == True,
        ).limit(1)
    )
    medical_record = medical_record_result.scalar_one_or_none()

    if medical_record is None:
        raise HTTPException(
            status_code=403,
            detail="You can only create discharge summaries for your own patients",
        )

    # Prevent duplicate summary for the same admission
    existing_result = await db.execute(
        select(DischargeSummary).where(
            DischargeSummary.admission_id == admission.id,
        )
    )
    existing_summary = existing_result.scalar_one_or_none()

    if existing_summary is not None:
        raise HTTPException(
            status_code=409,
            detail="A discharge summary already exists for this admission",
        )

    new_summary = DischargeSummary(
        admission_id=admission.id,
        patient_id=patient.id,
        doctor_id=doctor.id,
        hospital_id=hospital_id,
        final_diagnosis=summary_data.final_diagnosis,
        treatment_summary=summary_data.treatment_summary,
        discharge_medications=summary_data.discharge_medications,
        condition_at_discharge=summary_data.condition_at_discharge,
        follow_up_instructions=summary_data.follow_up_instructions,
    )

    try:
        db.add(new_summary)
        await db.commit()
        await db.refresh(new_summary)

    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Discharge summary could not be created because of a database constraint",
        )

    return new_summary


# ============================================================
# GET ALL DISCHARGE SUMMARIES
# Super Admin -> All hospitals
# Hospital Admin / Nurse -> Own hospital
# Doctor -> Own summaries
# Patient -> Own summaries
# ============================================================

@router.get("/", response_model=list[DischargeSummaryResponse])
async def get_all_discharge_summaries(
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot access discharge summaries",
        )

    query = select(DischargeSummary).where(
        DischargeSummary.is_active == True,
    )

    if current_user.role_id == 1:
        pass

    elif current_user.role_id == 8:
        query = query.where(
            DischargeSummary.patient_id == current_user.id,
        )

    elif current_user.role_id == 3:
        doctor_result = await db.execute(
            select(Doctor).where(
                Doctor.user_id == current_user.id,
                Doctor.is_active == True,
            )
        )
        doctor = doctor_result.scalar_one_or_none()

        if doctor is None:
            raise HTTPException(
                status_code=404,
                detail="Active doctor profile not found",
            )

        query = query.where(
            DischargeSummary.doctor_id == doctor.id,
        )

    elif current_user.role_id in [2, 4]:
        if current_user.hospital_id is None:
            raise HTTPException(
                status_code=403,
                detail="Hospital assignment not found",
            )

        query = query.where(
            DischargeSummary.hospital_id == current_user.hospital_id,
        )

    else:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to access discharge summaries",
        )

    result = await db.execute(
        query.order_by(DischargeSummary.created_at.desc())
    )

    return result.scalars().all()


# ============================================================
# GET DISCHARGE SUMMARY BY ID
# Role-based access
# ============================================================

@router.get("/{summary_id}", response_model=DischargeSummaryResponse)
async def get_discharge_summary(
    summary_id: int,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot access discharge summaries",
        )

    result = await db.execute(
        select(DischargeSummary).where(
            DischargeSummary.id == summary_id,
            DischargeSummary.is_active == True,
        )
    )
    summary = result.scalar_one_or_none()

    if summary is None:
        raise HTTPException(
            status_code=404,
            detail="Active discharge summary not found",
        )

    if current_user.role_id == 1:
        return summary

    if current_user.role_id == 8:
        if summary.patient_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="You can only access your own discharge summaries",
            )
        return summary

    if current_user.role_id == 3:
        doctor_result = await db.execute(
            select(Doctor).where(
                Doctor.user_id == current_user.id,
                Doctor.is_active == True,
            )
        )
        doctor = doctor_result.scalar_one_or_none()

        if doctor is None:
            raise HTTPException(
                status_code=404,
                detail="Active doctor profile not found",
            )

        if summary.doctor_id != doctor.id:
            raise HTTPException(
                status_code=403,
                detail="You can only access your own discharge summaries",
            )
        return summary

    if current_user.role_id in [2, 4]:
        if (
            current_user.hospital_id is None
            or summary.hospital_id != current_user.hospital_id
        ):
            raise HTTPException(
                status_code=403,
                detail="You can only access summaries from your hospital",
            )
        return summary

    raise HTTPException(
        status_code=403,
        detail="You are not authorized to access this discharge summary",
    )
