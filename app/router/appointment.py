
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, and_
from sqlalchemy.orm import aliased

from app.core.auth import get_current_user
from app.core.database import DBSessionDep
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.models.user import User
from app.schema.appointment import (
    AppointmentCreate,
    AppointmentUpdate,
    AppointmentResponse,
)

router = APIRouter(
    prefix="/api/appointments",
    tags=["Appointments"],
)

ALLOWED_STATUSES = ["Pending", "Completed", "Cancelled"]


# ============================================================
# HELPER: CHECK PATIENT AND DOCTOR HOSPITAL
# ============================================================

async def appointment_belongs_to_hospital(
    db,
    appointment: Appointment,
    hospital_id: int,
):
    doctor_result = await db.execute(
        select(User.hospital_id)
        .join(Doctor, Doctor.user_id == User.id)
        .where(Doctor.id == appointment.doctor_id)
    )

    doctor_hospital_id = doctor_result.scalar_one_or_none()

    patient_result = await db.execute(
        select(User.hospital_id).where(
            User.id == appointment.patient_id
        )
    )

    patient_hospital_id = patient_result.scalar_one_or_none()

    return (
        doctor_hospital_id == hospital_id
        and patient_hospital_id == hospital_id
    )


# ============================================================
# HELPER: DUPLICATE DOCTOR SLOT CHECK
# ============================================================

async def check_duplicate_slot(
    db,
    doctor_id: int,
    appointment_date: date,
    appointment_time,
    exclude_appointment_id: int = None,
):
    query = select(Appointment).where(
        and_(
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date == appointment_date,
            Appointment.appointment_time == appointment_time,
            Appointment.is_active == True,
        )
    )

    if exclude_appointment_id is not None:
        query = query.where(
            Appointment.id != exclude_appointment_id
        )

    result = await db.execute(query)

    existing = result.scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Doctor is already booked for this time slot"
        )


# ============================================================
# CREATE APPOINTMENT
#
# Super Admin (1) -> Any hospital
# Receptionist (5) -> Own hospital
# Patient (8) -> Self booking only
# ============================================================

@router.post("/", response_model=AppointmentResponse)
async def create_appointment(
    request: AppointmentCreate,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    if current_user.role_id not in [1, 5, 8]:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to book appointments"
        )

    # --------------------------------------------------------
    # PATIENT VALIDATION
    # --------------------------------------------------------

    if current_user.role_id == 8:

        if request.patient_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="Patients can book appointments only for themselves"
            )

        patient = current_user

    else:

        patient_result = await db.execute(
            select(User).where(
                User.id == request.patient_id,
                User.role_id == 8,
                User.is_active == True,
            )
        )

        patient = patient_result.scalar_one_or_none()

        if patient is None:
            raise HTTPException(
                status_code=404,
                detail="Active patient user not found"
            )

    # --------------------------------------------------------
    # PATIENT PROFILE VALIDATION
    # --------------------------------------------------------

    patient_profile_result = await db.execute(
        select(Patient).where(
            Patient.user_id == patient.id,
            Patient.is_active == True,
        )
    )

    patient_profile = patient_profile_result.scalar_one_or_none()

    if patient_profile is None:
        raise HTTPException(
            status_code=404,
            detail="Active patient profile not found"
        )

    if patient.hospital_id is None:
        raise HTTPException(
            status_code=400,
            detail="Patient is not assigned to a hospital"
        )

    # --------------------------------------------------------
    # DOCTOR VALIDATION
    # --------------------------------------------------------

    doctor_result = await db.execute(
        select(Doctor, User)
        .join(User, Doctor.user_id == User.id)
        .where(
            Doctor.id == request.doctor_id,
            Doctor.is_active == True,
            User.is_active == True,
        )
    )

    doctor_row = doctor_result.first()

    if doctor_row is None:
        raise HTTPException(
            status_code=404,
            detail="Active doctor not found"
        )

    doctor, doctor_user = doctor_row

    if doctor_user.hospital_id is None:
        raise HTTPException(
            status_code=400,
            detail="Doctor is not assigned to a hospital"
        )

    # --------------------------------------------------------
    # HOSPITAL VALIDATION
    # --------------------------------------------------------

    if patient.hospital_id != doctor_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="Patient and doctor must belong to the same hospital"
        )

    # Receptionist can book only in own hospital
    if current_user.role_id == 5:

        if current_user.hospital_id is None:
            raise HTTPException(
                status_code=400,
                detail="Receptionist is not assigned to a hospital"
            )

        if (
            patient.hospital_id != current_user.hospital_id
            or doctor_user.hospital_id != current_user.hospital_id
        ):
            raise HTTPException(
                status_code=403,
                detail="You can book appointments only for your hospital"
            )

    # Patient can book only in own hospital
    if current_user.role_id == 8:

        if patient.hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=403,
                detail="You can book appointments only in your hospital"
            )

    # --------------------------------------------------------
    # DATE VALIDATION
    # --------------------------------------------------------

    if request.appointment_date < date.today():
        raise HTTPException(
            status_code=400,
            detail="Appointment date cannot be in the past"
        )

    # --------------------------------------------------------
    # DUPLICATE SLOT VALIDATION
    # --------------------------------------------------------

    await check_duplicate_slot(
        db,
        request.doctor_id,
        request.appointment_date,
        request.appointment_time,
    )

    # --------------------------------------------------------
    # CREATE APPOINTMENT
    # --------------------------------------------------------

    appointment = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        appointment_date=request.appointment_date,
        appointment_time=request.appointment_time,
        reason=request.reason,
    )

    db.add(appointment)

    await db.commit()
    await db.refresh(appointment)

    return appointment


# ============================================================
# GET ALL APPOINTMENTS
#
# Super Admin -> All hospitals
# Hospital Admin -> Own hospital
# Doctor -> Own appointments
# Nurse -> Own hospital
# Receptionist -> Own hospital
# Patient -> Own appointments
# ============================================================

@router.get("/", response_model=list[AppointmentResponse])
async def get_all_appointments(
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    # SUPER ADMIN
    if current_user.role_id == 1:

        result = await db.execute(
            select(Appointment)
        )

    # PATIENT
    elif current_user.role_id == 8:

        result = await db.execute(
            select(Appointment).where(
                Appointment.patient_id == current_user.id
            )
        )

    # DOCTOR
    elif current_user.role_id == 3:

        doctor_result = await db.execute(
            select(Doctor).where(
                Doctor.user_id == current_user.id
            )
        )

        doctor = doctor_result.scalar_one_or_none()

        if doctor is None:
            raise HTTPException(
                status_code=404,
                detail="Doctor profile not found"
            )

        result = await db.execute(
            select(Appointment).where(
                Appointment.doctor_id == doctor.id
            )
        )

    # HOSPITAL ADMIN / NURSE / RECEPTIONIST
    elif current_user.role_id in [2, 4, 5]:

        if current_user.hospital_id is None:
            raise HTTPException(
                status_code=400,
                detail="User is not assigned to a hospital"
            )

        patient_user = aliased(User)

        result = await db.execute(
            select(Appointment)
            .join(
                Doctor,
                Appointment.doctor_id == Doctor.id
            )
            .join(
                User,
                Doctor.user_id == User.id
            )
            .join(
                patient_user,
                Appointment.patient_id == patient_user.id
            )
            .where(
                User.hospital_id == current_user.hospital_id,
                patient_user.hospital_id == current_user.hospital_id,
            )
        )

    else:

        raise HTTPException(
            status_code=403,
            detail="You are not authorized to view appointments"
        )

    return result.scalars().all()


# ============================================================
# GET APPOINTMENT BY ID
# ============================================================

@router.get("/{appointment_id}", response_model=AppointmentResponse)
async def get_appointment(
    appointment_id: int,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    result = await db.execute(
        select(Appointment).where(
            Appointment.id == appointment_id
        )
    )

    appointment = result.scalar_one_or_none()

    if appointment is None:
        raise HTTPException(
            status_code=404,
            detail="Appointment not found"
        )

    role_id = current_user.role_id

    # SUPER ADMIN
    if role_id == 1:
        return appointment

    # PATIENT
    elif role_id == 8:

        if appointment.patient_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="You can only access your own appointments"
            )

        return appointment

    # DOCTOR
    elif role_id == 3:

        doctor_result = await db.execute(
            select(Doctor).where(
                Doctor.user_id == current_user.id
            )
        )

        doctor = doctor_result.scalar_one_or_none()

        if doctor is None:
            raise HTTPException(
                status_code=404,
                detail="Doctor profile not found"
            )

        if appointment.doctor_id != doctor.id:
            raise HTTPException(
                status_code=403,
                detail="You can only access your own appointments"
            )

        return appointment

    # HOSPITAL ADMIN / NURSE / RECEPTIONIST
    elif role_id in [2, 4, 5]:

        if current_user.hospital_id is None:
            raise HTTPException(
                status_code=400,
                detail="User is not assigned to a hospital"
            )

        allowed = await appointment_belongs_to_hospital(
            db,
            appointment,
            current_user.hospital_id,
        )

        if not allowed:
            raise HTTPException(
                status_code=403,
                detail="You can only access appointments from your hospital"
            )

        return appointment

    raise HTTPException(
        status_code=403,
        detail="You are not authorized to access this appointment"
    )


# ============================================================
# UPDATE APPOINTMENT
#
# Super Admin -> Any appointment
# Hospital Admin -> Own hospital
# Doctor -> Own appointments
# Receptionist -> Own hospital
# Patient -> Cancel own appointment only
# ============================================================

@router.put("/{appointment_id}", response_model=AppointmentResponse)
async def update_appointment(
    appointment_id: int,
    request: AppointmentUpdate,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    result = await db.execute(
        select(Appointment).where(
            Appointment.id == appointment_id
        )
    )

    appointment = result.scalar_one_or_none()

    if appointment is None:
        raise HTTPException(
            status_code=404,
            detail="Appointment not found"
        )

    role_id = current_user.role_id

    # PATIENT: CANCEL ONLY
    if role_id == 8:

        if appointment.patient_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="You can update only your own appointments"
            )

        if request.status != "Cancelled":
            raise HTTPException(
                status_code=403,
                detail="Patients can only cancel their appointments"
            )

        if not appointment.is_active:
            raise HTTPException(
                status_code=400,
                detail="Appointment is already cancelled"
            )

        appointment.status = "Cancelled"
        appointment.is_active = False

    # SUPER ADMIN / HOSPITAL ADMIN / DOCTOR / RECEPTIONIST
    elif role_id in [1, 2, 3, 5]:

        # HOSPITAL ADMIN / RECEPTIONIST
        if role_id in [2, 5]:

            if current_user.hospital_id is None:
                raise HTTPException(
                    status_code=400,
                    detail="User is not assigned to a hospital"
                )

            allowed = await appointment_belongs_to_hospital(
                db,
                appointment,
                current_user.hospital_id,
            )

            if not allowed:
                raise HTTPException(
                    status_code=403,
                    detail="You can update appointments only from your hospital"
                )

        # DOCTOR
        elif role_id == 3:

            doctor_result = await db.execute(
                select(Doctor).where(
                    Doctor.user_id == current_user.id
                )
            )

            doctor = doctor_result.scalar_one_or_none()

            if doctor is None:
                raise HTTPException(
                    status_code=404,
                    detail="Doctor profile not found"
                )

            if appointment.doctor_id != doctor.id:
                raise HTTPException(
                    status_code=403,
                    detail="You can update only your own appointments"
                )

        # DATE VALIDATION
        if request.appointment_date < date.today():
            raise HTTPException(
                status_code=400,
                detail="Appointment date cannot be in the past"
            )

        # STATUS VALIDATION
        if request.status not in ALLOWED_STATUSES:
            raise HTTPException(
                status_code=400,
                detail="Invalid appointment status"
            )

        if request.status == "Cancelled" and request.is_active:
            raise HTTPException(
                status_code=400,
                detail="Cancelled appointment cannot be active"
            )

        if not request.is_active and request.status != "Cancelled":
            raise HTTPException(
                status_code=400,
                detail="Inactive appointment must have Cancelled status"
            )

        # DUPLICATE SLOT CHECK DURING UPDATE
        if request.is_active:

            await check_duplicate_slot(
                db,
                appointment.doctor_id,
                request.appointment_date,
                request.appointment_time,
                exclude_appointment_id=appointment.id,
            )

        appointment.appointment_date = request.appointment_date
        appointment.appointment_time = request.appointment_time
        appointment.reason = request.reason
        appointment.status = request.status
        appointment.is_active = request.is_active

    else:

        raise HTTPException(
            status_code=403,
            detail="You are not authorized to update appointments"
        )

    await db.commit()
    await db.refresh(appointment)

    return appointment


# ============================================================
# CANCEL APPOINTMENT
#
# Super Admin -> Any appointment
# Hospital Admin -> Own hospital
# Doctor -> Own appointments
# Receptionist -> Own hospital
# Patient -> Own appointments
# Nurse -> Not allowed
# ============================================================

@router.delete("/{appointment_id}")
async def cancel_appointment(
    appointment_id: int,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    result = await db.execute(
        select(Appointment).where(
            Appointment.id == appointment_id
        )
    )

    appointment = result.scalar_one_or_none()

    if appointment is None:
        raise HTTPException(
            status_code=404,
            detail="Appointment not found"
        )

    if not appointment.is_active:
        raise HTTPException(
            status_code=400,
            detail="Appointment is already cancelled"
        )

    role_id = current_user.role_id

    # SUPER ADMIN
    if role_id == 1:
        pass

    # PATIENT
    elif role_id == 8:

        if appointment.patient_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="You can only cancel your own appointments"
            )

    # DOCTOR
    elif role_id == 3:

        doctor_result = await db.execute(
            select(Doctor).where(
                Doctor.user_id == current_user.id
            )
        )

        doctor = doctor_result.scalar_one_or_none()

        if doctor is None:
            raise HTTPException(
                status_code=404,
                detail="Doctor profile not found"
            )

        if appointment.doctor_id != doctor.id:
            raise HTTPException(
                status_code=403,
                detail="You can only cancel your own appointments"
            )

    # HOSPITAL ADMIN / RECEPTIONIST
    elif role_id in [2, 5]:

        if current_user.hospital_id is None:
            raise HTTPException(
                status_code=400,
                detail="User is not assigned to a hospital"
            )

        allowed = await appointment_belongs_to_hospital(
            db,
            appointment,
            current_user.hospital_id,
        )

        if not allowed:
            raise HTTPException(
                status_code=403,
                detail="You can cancel appointments only from your hospital"
            )

    else:

        raise HTTPException(
            status_code=403,
            detail="You are not authorized to cancel appointments"
        )

    # SOFT DELETE
    appointment.is_active = False
    appointment.status = "Cancelled"

    await db.commit()

    return {
        "message": "Appointment cancelled successfully"
    }
