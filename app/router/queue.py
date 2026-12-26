
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.auth import get_current_user
from app.core.database import DBSessionDep

from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.models.queue import Queue
from app.models.user import User

from app.schema.queue import (
    QueueCreate,
    QueueUpdate,
    QueueResponse
)


router = APIRouter(
    prefix="/api/queues",
    tags=["Queues"]
)


# ============================================================
# CREATE QUEUE
# Receptionist -> Own hospital appointments only
# ============================================================

@router.post("/", response_model=QueueResponse)
async def create_queue(
    queue_data: QueueCreate,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    # Only Receptionist
    if current_user.role_id != 5:
        raise HTTPException(
            status_code=403,
            detail="Only Receptionist can create queue"
        )

    if current_user.hospital_id is None:
        raise HTTPException(
            status_code=403,
            detail="Receptionist is not assigned to a hospital"
        )

    # --------------------------------------------------------
    # Get active appointment
    # --------------------------------------------------------

    result = await db.execute(
        select(Appointment).where(
            Appointment.id == queue_data.appointment_id,
            Appointment.is_active == True
        )
    )

    appointment = result.scalar_one_or_none()

    if appointment is None:
        raise HTTPException(
            status_code=404,
            detail="Active appointment not found"
        )

    # Only Pending appointments
    if appointment.status != "Pending":
        raise HTTPException(
            status_code=400,
            detail="Only pending appointments can enter the queue"
        )

    # --------------------------------------------------------
    # Appointment date validation
    # --------------------------------------------------------

    today = date.today()

    if appointment.appointment_date != today:
        raise HTTPException(
            status_code=400,
            detail="Only today's appointments can enter the queue"
        )

    # --------------------------------------------------------
    # Get active patient user
    # --------------------------------------------------------

    patient_result = await db.execute(
        select(User).where(
            User.id == appointment.patient_id,
            User.role_id == 8,
            User.is_active == True
        )
    )

    patient_user = patient_result.scalar_one_or_none()

    if patient_user is None:
        raise HTTPException(
            status_code=404,
            detail="Active patient not found"
        )

    # --------------------------------------------------------
    # Check active patient profile
    # --------------------------------------------------------

    profile_result = await db.execute(
        select(Patient).where(
            Patient.user_id == patient_user.id,
            Patient.is_active == True
        )
    )

    patient_profile = profile_result.scalar_one_or_none()

    if patient_profile is None:
        raise HTTPException(
            status_code=404,
            detail="Active patient profile not found"
        )

    # --------------------------------------------------------
    # Get active doctor
    # --------------------------------------------------------

    doctor_result = await db.execute(
        select(Doctor).where(
            Doctor.id == appointment.doctor_id,
            Doctor.is_active == True
        )
    )

    doctor = doctor_result.scalar_one_or_none()

    if doctor is None:
        raise HTTPException(
            status_code=404,
            detail="Active doctor not found"
        )

    # --------------------------------------------------------
    # Get active doctor user
    # --------------------------------------------------------

    doctor_user_result = await db.execute(
        select(User).where(
            User.id == doctor.user_id,
            User.role_id == 3,
            User.is_active == True
        )
    )

    doctor_user = doctor_user_result.scalar_one_or_none()

    if doctor_user is None:
        raise HTTPException(
            status_code=404,
            detail="Active doctor user not found"
        )

    # --------------------------------------------------------
    # Hospital validation
    # --------------------------------------------------------

    if (
        patient_user.hospital_id != doctor_user.hospital_id
        or patient_user.hospital_id != current_user.hospital_id
    ):
        raise HTTPException(
            status_code=403,
            detail="You can create queues only for appointments from your hospital"
        )

    # --------------------------------------------------------
    # Check appointment already has a queue
    # --------------------------------------------------------

    existing_result = await db.execute(
        select(Queue).where(
            Queue.appointment_id == appointment.id
        )
    )

    existing_queue = existing_result.scalar_one_or_none()

    if existing_queue:
        raise HTTPException(
            status_code=400,
            detail="Queue already exists for this appointment"
        )

    # --------------------------------------------------------
    # Get today's queues for this doctor
    # Include inactive records to avoid reusing old tokens
    # --------------------------------------------------------

    token_result = await db.execute(
        select(Queue).where(
            Queue.queue_date == today,
            Queue.doctor_id == appointment.doctor_id
        )
    )

    existing_queues = token_result.scalars().all()

    # --------------------------------------------------------
    # Generate next token
    # --------------------------------------------------------

    if existing_queues:
        next_token = max(
            queue.token_number
            for queue in existing_queues
        ) + 1
    else:
        next_token = 1

    # --------------------------------------------------------
    # Create queue
    # --------------------------------------------------------

    queue = Queue(
        appointment_id=appointment.id,
        patient_id=appointment.patient_id,
        doctor_id=appointment.doctor_id,
        token_number=next_token,
        queue_date=today,
        status="WAITING",
        is_active=True
    )

    db.add(queue)

    # --------------------------------------------------------
    # Handle concurrent duplicate token creation
    # --------------------------------------------------------

    try:
        await db.commit()
        await db.refresh(queue)

    except IntegrityError:
        await db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Queue token conflict. Please try again."
        )

    return queue

# ============================================================
# GET ALL QUEUES
# ============================================================

@router.get("/", response_model=list[QueueResponse])
async def get_all_queues(
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    # --------------------------------------------------------
    # Super Admin -> All active queues
    # --------------------------------------------------------

    if current_user.role_id == 1:

        result = await db.execute(
            select(Queue).where(
                Queue.is_active == True
            )
        )

    # --------------------------------------------------------
    # Receptionist -> Own hospital queues
    # --------------------------------------------------------

    elif current_user.role_id == 5:

        result = await db.execute(
            select(Queue)
            .join(User, Queue.patient_id == User.id)
            .where(
                Queue.is_active == True,
                User.hospital_id == current_user.hospital_id
            )
        )

    # --------------------------------------------------------
    # Doctor -> Own queues
    # --------------------------------------------------------

    elif current_user.role_id == 3:

        result = await db.execute(
            select(Queue)
            .join(Doctor, Queue.doctor_id == Doctor.id)
            .where(
                Queue.is_active == True,
                Doctor.user_id == current_user.id
            )
        )

    # --------------------------------------------------------
    # Patient -> Own queues
    # --------------------------------------------------------

    elif current_user.role_id == 8:

        result = await db.execute(
            select(Queue).where(
                Queue.is_active == True,
                Queue.patient_id == current_user.id
            )
        )

    else:

        raise HTTPException(
            status_code=403,
            detail="You are not authorized to view queues"
        )

    return result.scalars().all()


# ============================================================
# GET QUEUE BY ID
# ============================================================

@router.get("/{queue_id}", response_model=QueueResponse)
async def get_queue_by_id(
    queue_id: int,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    # --------------------------------------------------------
    # Get queue and patient hospital
    # --------------------------------------------------------

    result = await db.execute(
        select(
            Queue,
            User.hospital_id
        )
        .join(User, Queue.patient_id == User.id)
        .where(
            Queue.id == queue_id,
            Queue.is_active == True
        )
    )

    row = result.first()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Active queue not found"
        )

    queue, patient_hospital_id = row

    # --------------------------------------------------------
    # Super Admin
    # --------------------------------------------------------

    if current_user.role_id == 1:
        return queue

    # --------------------------------------------------------
    # Receptionist -> Same hospital
    # --------------------------------------------------------

    if current_user.role_id == 5:

        if patient_hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=403,
                detail="You are not authorized to view this queue"
            )

        return queue

    # --------------------------------------------------------
    # Doctor -> Own queues
    # --------------------------------------------------------

    if current_user.role_id == 3:

        doctor_result = await db.execute(
            select(Queue)
            .join(Doctor, Queue.doctor_id == Doctor.id)
            .where(
                Queue.id == queue_id,
                Queue.is_active == True,
                Doctor.user_id == current_user.id
            )
        )

        doctor_queue = doctor_result.scalar_one_or_none()

        if doctor_queue is None:
            raise HTTPException(
                status_code=403,
                detail="You are not authorized to view this queue"
            )

        return doctor_queue

    # --------------------------------------------------------
    # Patient -> Own queue
    # --------------------------------------------------------

    if current_user.role_id == 8:

        if queue.patient_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="You are not authorized to view this queue"
            )

        return queue

    # --------------------------------------------------------
    # Other roles
    # --------------------------------------------------------

    raise HTTPException(
        status_code=403,
        detail="You are not authorized to view queues"
    )



# ============================================================
# UPDATE QUEUE STATUS
# ============================================================

@router.patch("/{queue_id}", response_model=QueueResponse)
async def update_queue(
    queue_id: int,
    queue_data: QueueUpdate,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    # --------------------------------------------------------
    # Get queue and patient hospital
    # --------------------------------------------------------

    result = await db.execute(
        select(
            Queue,
            User.hospital_id
        )
        .join(User, Queue.patient_id == User.id)
        .where(
            Queue.id == queue_id,
            Queue.is_active == True
        )
    )

    row = result.first()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Active queue not found"
        )

    queue, patient_hospital_id = row

    # --------------------------------------------------------
    # Validate status
    # --------------------------------------------------------

    allowed_statuses = {
        "WAITING",
        "CALLED",
        "IN_CONSULTATION",
        "COMPLETED",
        "CANCELLED"
    }

    if queue_data.status is not None:
        if queue_data.status not in allowed_statuses:
            raise HTTPException(
                status_code=400,
                detail="Invalid queue status"
            )

    # --------------------------------------------------------
    # Super Admin
    # --------------------------------------------------------

    if current_user.role_id == 1:
        pass

    # --------------------------------------------------------
    # Receptionist -> Same hospital
    # --------------------------------------------------------

    elif current_user.role_id == 5:

        if patient_hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=403,
                detail="You are not authorized to update this queue"
            )

    # --------------------------------------------------------
    # Doctor -> Own queue
    # --------------------------------------------------------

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
                detail="Doctor profile not found"
            )

        if queue.doctor_id != doctor.id:
            raise HTTPException(
                status_code=403,
                detail="You are not authorized to update this queue"
            )

    else:

        raise HTTPException(
            status_code=403,
            detail="You are not authorized to update queues"
        )

    # --------------------------------------------------------
    # Update status
    # --------------------------------------------------------

    if queue_data.status is not None:
        queue.status = queue_data.status

    await db.commit()
    await db.refresh(queue)

    return queue
# ============================================================
# DELETE QUEUE - SOFT DELETE
# ============================================================

@router.delete("/{queue_id}")
async def delete_queue(
    queue_id: int,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    # Get active queue and patient hospital
    result = await db.execute(
        select(
            Queue,
            User.hospital_id
        )
        .join(User, Queue.patient_id == User.id)
        .where(
            Queue.id == queue_id,
            Queue.is_active == True
        )
    )

    row = result.first()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Active queue not found"
        )

    queue, patient_hospital_id = row

    # Super Admin
    if current_user.role_id == 1:
        pass

    # Receptionist -> Same hospital
    elif current_user.role_id == 5:

        if patient_hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=403,
                detail="You are not authorized to delete this queue"
            )

    # Doctor -> Own queue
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
                detail="Doctor profile not found"
            )

        if queue.doctor_id != doctor.id:
            raise HTTPException(
                status_code=403,
                detail="You are not authorized to delete this queue"
            )

    else:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to delete queues"
        )

        # Soft delete
    queue_id = queue.id
    queue.is_active = False

    await db.commit()

    return {
        "message": "Queue deleted successfully",
        "queue_id": queue_id
    }