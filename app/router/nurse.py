
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.core.auth import (
    get_current_user,
    require_hospital_admin,
    require_nurse,
)
from app.core.database import DBSessionDep

from app.models.nurse import Nurse
from app.models.user import User
from app.models.department import Department

from app.schema.nurse import (
    NurseCreate,
    NurseUpdate,
    NurseResponse,
)

router = APIRouter(
    prefix="/api/nurses",
    tags=["Nurses"],
)


# ============================================================
# CREATE NURSE
# Hospital Admin only
# ============================================================

@router.post("/", response_model=NurseResponse)
async def create_nurse(
    nurse: NurseCreate,
    db: DBSessionDep,
    current_user: User = Depends(require_hospital_admin),
):

    # Get selected user
    result = await db.execute(
        select(User).where(User.id == nurse.user_id)
    )
    db_user = result.scalar_one_or_none()

    if db_user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    # User must be active
    if not db_user.is_active:
        raise HTTPException(
            status_code=400,
            detail="Cannot create a nurse profile for an inactive user"
        )

    # User must have Nurse role (role_id = 4)
    if db_user.role_id != 4:
        raise HTTPException(
            status_code=400,
            detail="Selected user is not a Nurse"
        )

    # Hospital restriction
    if db_user.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only create nurses for your hospital"
        )

    # Get department
    result = await db.execute(
        select(Department).where(
            Department.id == nurse.department_id
        )
    )
    department = result.scalar_one_or_none()

    if department is None:
        raise HTTPException(
            status_code=404,
            detail="Department not found"
        )

    if department.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only assign nurses to departments from your hospital"
        )

    if not department.is_active:
        raise HTTPException(
            status_code=400,
            detail="Cannot assign nurse to an inactive department"
        )

    # Duplicate profile check
    result = await db.execute(
        select(Nurse).where(
            Nurse.user_id == nurse.user_id
        )
    )
    existing = result.scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Nurse profile already exists"
        )

    # Create nurse
    new_nurse = Nurse(
        user_id=nurse.user_id,
        department_id=nurse.department_id,
        qualification=nurse.qualification,
        experience=nurse.experience,
        is_active=True,
    )

    db.add(new_nurse)
    await db.commit()
    await db.refresh(new_nurse)

    return new_nurse


# ============================================================
# GET MY NURSE PROFILE
# Nurse only
# ============================================================

@router.get("/my-profile")
async def get_my_nurse_profile(
    db: DBSessionDep,
    current_user: User = Depends(require_nurse),
):

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot access nurse profiles"
        )

    result = await db.execute(
        select(Nurse).where(
            Nurse.user_id == current_user.id,
            Nurse.is_active.is_(True),
        )
    )
    nurse = result.scalar_one_or_none()

    if nurse is None:
        raise HTTPException(
            status_code=404,
            detail="Active nurse profile not found"
        )

    return {
        "user_id": current_user.id,
        "username": current_user.username,
        "nurse_id": nurse.id,
        "hospital_id": current_user.hospital_id,
    }


# ============================================================
# GET NURSE BY ID
# Super Admin + Hospital Admin + Doctor + Nurse
# Active nurses and active users only
# ============================================================

@router.get("/{nurse_id}", response_model=NurseResponse)
async def get_nurse(
    nurse_id: int,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    if current_user.role_id not in [1, 2, 3, 4]:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to access nurses"
        )

    result = await db.execute(
        select(Nurse)
        .join(User, Nurse.user_id == User.id)
        .where(
            Nurse.id == nurse_id,
            Nurse.is_active.is_(True),
            User.is_active.is_(True),
        )
    )
    nurse = result.scalar_one_or_none()

    if nurse is None:
        raise HTTPException(
            status_code=404,
            detail="Active nurse not found"
        )

    # Super Admin can view active nurses from all hospitals
    if current_user.role_id == 1:
        return nurse

    # Other permitted roles: own hospital only
    user_result = await db.execute(
        select(User).where(User.id == nurse.user_id)
    )
    nurse_user = user_result.scalar_one_or_none()

    if nurse_user is None:
        raise HTTPException(
            status_code=404,
            detail="Nurse user not found"
        )

    if nurse_user.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only access nurses from your hospital"
        )

    return nurse


# ============================================================
# GET ALL NURSES
# Super Admin + Hospital Admin + Doctor + Nurse
# Active nurses and active users only
# ============================================================

@router.get("/", response_model=list[NurseResponse])
async def get_all_nurses(
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    if current_user.role_id not in [1, 2, 3, 4]:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to access nurses"
        )

    query = (
        select(Nurse)
        .join(User, Nurse.user_id == User.id)
        .where(
            Nurse.is_active.is_(True),
            User.is_active.is_(True),
        )
    )

    # Hospital restriction for non-super-admin users
    if current_user.role_id != 1:
        query = query.where(
            User.hospital_id == current_user.hospital_id
        )

    result = await db.execute(query)
    return result.scalars().all()


# ============================================================
# UPDATE NURSE
# Hospital Admin only
# ============================================================

@router.put("/{nurse_id}", response_model=NurseResponse)
async def update_nurse(
    nurse_id: int,
    request: NurseUpdate,
    db: DBSessionDep,
    current_user: User = Depends(require_hospital_admin),
):

    result = await db.execute(
        select(Nurse).where(Nurse.id == nurse_id)
    )
    nurse = result.scalar_one_or_none()

    if nurse is None:
        raise HTTPException(
            status_code=404,
            detail="Nurse not found"
        )

    if not nurse.is_active:
        raise HTTPException(
            status_code=400,
            detail="Cannot update an inactive nurse"
        )

    user_result = await db.execute(
        select(User).where(User.id == nurse.user_id)
    )
    nurse_user = user_result.scalar_one_or_none()

    if nurse_user is None:
        raise HTTPException(
            status_code=404,
            detail="Nurse user not found"
        )

    if not nurse_user.is_active:
        raise HTTPException(
            status_code=400,
            detail="Cannot update a nurse whose user account is inactive"
        )

    if nurse_user.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only update nurses from your hospital"
        )

    department_result = await db.execute(
        select(Department).where(
            Department.id == request.department_id
        )
    )
    department = department_result.scalar_one_or_none()

    if department is None:
        raise HTTPException(
            status_code=404,
            detail="Department not found"
        )

    if department.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only assign nurses to departments from your hospital"
        )

    if not department.is_active:
        raise HTTPException(
            status_code=400,
            detail="Cannot assign nurse to an inactive department"
        )

    nurse.department_id = request.department_id
    nurse.qualification = request.qualification
    nurse.experience = request.experience
    nurse.is_active = request.is_active

    await db.commit()
    await db.refresh(nurse)

    return nurse


# ============================================================
# DELETE NURSE
# Hospital Admin only
# Soft delete
# ============================================================

@router.delete("/{nurse_id}")
async def delete_nurse(
    nurse_id: int,
    db: DBSessionDep,
    current_user: User = Depends(require_hospital_admin),
):

    result = await db.execute(
        select(Nurse).where(Nurse.id == nurse_id)
    )
    nurse = result.scalar_one_or_none()

    if nurse is None:
        raise HTTPException(
            status_code=404,
            detail="Nurse not found"
        )

    user_result = await db.execute(
        select(User).where(User.id == nurse.user_id)
    )
    nurse_user = user_result.scalar_one_or_none()

    if nurse_user is None:
        raise HTTPException(
            status_code=404,
            detail="Nurse user not found"
        )

    if nurse_user.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only delete nurses from your hospital"
        )

    if not nurse.is_active:
        raise HTTPException(
            status_code=400,
            detail="Nurse is already inactive"
        )

    # Soft delete
    nurse.is_active = False

    await db.commit()

    return {
        "message": "Nurse deleted successfully"
    }
