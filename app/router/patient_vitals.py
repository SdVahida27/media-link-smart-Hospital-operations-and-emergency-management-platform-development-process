from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.core.auth import require_nurse
from app.core.database import DBSessionDep

from app.models.patient import Patient
from app.models.patient_vitals import PatientVitals
from app.models.nurse import Nurse
from app.models.user import User

from app.schema.patient_vitals import (
    PatientVitalsCreate,
    PatientVitalsResponse,
)


router = APIRouter(
    prefix="/api/patient-vitals",
    tags=["Patient Vitals"],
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


@router.post("/", response_model=PatientVitalsResponse, status_code=201)
async def record_patient_vitals(
    request: PatientVitalsCreate,
    db: DBSessionDep,
    current_user: User = Depends(require_nurse),
):
    nurse = await get_active_nurse(db, current_user)

    if current_user.hospital_id is None:
        raise HTTPException(
            status_code=403,
            detail="Nurse is not assigned to a hospital",
        )

    result = await db.execute(
        select(Patient, User.hospital_id)
        .join(User, Patient.user_id == User.id)
        .where(
            Patient.id == request.patient_id,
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

    if patient_hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can record vitals only for patients in your hospital",
        )

    vitals = PatientVitals(
        patient_id=patient.id,
        nurse_id=nurse.id,
        hospital_id=current_user.hospital_id,
        systolic_bp=request.systolic_bp,
        diastolic_bp=request.diastolic_bp,
        pulse_rate=request.pulse_rate,
        temperature=request.temperature,
        spo2=request.spo2,
        respiratory_rate=request.respiratory_rate,
        height_cm=request.height_cm,
        weight_kg=request.weight_kg,
        notes=request.notes,
    )

    db.add(vitals)
    await db.commit()
    await db.refresh(vitals)

    return vitals


@router.get(
    "/patient/{patient_id}",
    response_model=list[PatientVitalsResponse],
)
async def get_patient_vitals_history(
    patient_id: int,
    db: DBSessionDep,
    current_user: User = Depends(require_nurse),
):
    await get_active_nurse(db, current_user)

    if current_user.hospital_id is None:
        raise HTTPException(
            status_code=403,
            detail="Nurse is not assigned to a hospital",
        )

    result = await db.execute(
        select(Patient.id, User.hospital_id)
        .join(User, Patient.user_id == User.id)
        .where(
            Patient.id == patient_id,
            Patient.is_active.is_(True),
            User.is_active.is_(True),
        )
    )
    patient_row = result.first()

    if patient_row is None:
        raise HTTPException(
            status_code=404,
            detail="Active patient not found",
        )

    if patient_row.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can view vitals only for patients in your hospital",
        )

    result = await db.execute(
        select(PatientVitals)
        .where(
            PatientVitals.patient_id == patient_id,
            PatientVitals.hospital_id == current_user.hospital_id,
        )
        .order_by(PatientVitals.recorded_at.desc(), PatientVitals.id.desc())
    )

    return result.scalars().all()
