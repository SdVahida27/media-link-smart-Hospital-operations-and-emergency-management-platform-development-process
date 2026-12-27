from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.core.auth import (
    require_nurse,
    require_medical_record_viewer,
)
from app.core.database import DBSessionDep

from app.models.patient import Patient
from app.models.nurse import Nurse
from app.models.nursing_note import NursingNote
from app.models.user import User

from app.schema.nursing_note import (
    NursingNoteCreate,
    NursingNoteResponse,
)


router = APIRouter(
    prefix="/api/nursing-notes",
    tags=["Nursing Notes"],
)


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


async def validate_patient_hospital(
    db: DBSessionDep,
    patient_id: int,
    hospital_id: int,
):
    result = await db.execute(
        select(Patient, User.hospital_id)
        .join(User, Patient.user_id == User.id)
        .where(
            Patient.id == patient_id,
            Patient.is_active.is_(True),
            User.is_active.is_(True),
        )
    )

    row = result.first()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Active patient not found",
        )

    patient, patient_hospital_id = row

    if patient_hospital_id != hospital_id:
        raise HTTPException(
            status_code=403,
            detail="Patient belongs to another hospital",
        )

    return patient


# ============================================================
# CREATE NURSING NOTE - NURSE ONLY
# ============================================================

@router.post(
    "/",
    response_model=NursingNoteResponse,
    status_code=201,
)
async def create_nursing_note(
    request: NursingNoteCreate,
    db: DBSessionDep,
    current_user: User = Depends(require_nurse),
):

    nurse = await get_active_nurse(db, current_user)

    if current_user.hospital_id is None:
        raise HTTPException(
            status_code=403,
            detail="Nurse is not assigned to a hospital",
        )

    patient = await validate_patient_hospital(
        db,
        request.patient_id,
        current_user.hospital_id,
    )

    nursing_note = NursingNote(
        patient_id=patient.id,
        nurse_id=nurse.id,
        hospital_id=current_user.hospital_id,
        note_type=request.note_type,
        note=request.note,
    )

    db.add(nursing_note)

    await db.commit()
    await db.refresh(nursing_note)

    return nursing_note


# ============================================================
# VIEW PATIENT NURSING NOTES
# NURSE / DOCTOR / HOSPITAL ADMIN / SUPER ADMIN
# ============================================================

@router.get(
    "/patient/{patient_id}",
    response_model=list[NursingNoteResponse],
)
async def get_patient_nursing_notes(
    patient_id: int,
    db: DBSessionDep,
    current_user: User = Depends(
        require_medical_record_viewer
    ),
):

    # Super Admin can view records across hospitals.
    if current_user.role_id == 1:

        result = await db.execute(
            select(Patient.id)
            .join(User, Patient.user_id == User.id)
            .where(
                Patient.id == patient_id,
                Patient.is_active.is_(True),
                User.is_active.is_(True),
            )
        )

        if result.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=404,
                detail="Active patient not found",
            )

        hospital_filter = None

    else:

        if current_user.hospital_id is None:
            raise HTTPException(
                status_code=403,
                detail="User is not assigned to a hospital",
            )

        # Nurse must have an active nurse profile.
        if current_user.role_id == 4:
            await get_active_nurse(db, current_user)

        # Check patient belongs to the user's hospital.
        await validate_patient_hospital(
            db,
            patient_id,
            current_user.hospital_id,
        )

        hospital_filter = current_user.hospital_id

    query = select(NursingNote).where(
        NursingNote.patient_id == patient_id,
        NursingNote.is_active.is_(True),
    )

    if hospital_filter is not None:
        query = query.where(
            NursingNote.hospital_id == hospital_filter
        )

    query = query.order_by(
        NursingNote.recorded_at.desc(),
        NursingNote.id.desc(),
    )

    result = await db.execute(query)

    return result.scalars().all()