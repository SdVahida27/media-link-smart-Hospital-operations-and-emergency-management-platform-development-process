
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.database import DBSessionDep
from app.core.auth import get_current_user

from app.models.department import Department
from app.models.user import User
from app.models.hospital import Hospital
from app.models.doctor import Doctor
from app.models.nurse import Nurse

from app.schema.department import (
    DepartmentCreate,
    DepartmentUpdate,
    DepartmentResponse,
)


router = APIRouter(
    prefix="/api/departments",
    tags=["Departments"]
)


# ============================================================
# DEPARTMENT ADMIN PERMISSION
# Super Admin    -> All hospitals
# Hospital Admin -> Own hospital only
# ============================================================

async def require_department_admin(
    current_user: User = Depends(get_current_user),
):
    if current_user.role_id not in [1, 2]:
        raise HTTPException(
            status_code=403,
            detail="Only Super Admin or Hospital Admin can access this resource"
        )

    return current_user


# ============================================================
# CREATE DEPARTMENT
# ============================================================

@router.post(
    "/",
    response_model=DepartmentResponse
)
async def create_department(
    department: DepartmentCreate,
    db: DBSessionDep,
    current_user: User = Depends(require_department_admin),
):

    # Hospital Admin can create only in own hospital
    if current_user.role_id == 2:
        if department.hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=403,
                detail="You can only create departments for your hospital"
            )

    # Check hospital exists and is active
    hospital_result = await db.execute(
        select(Hospital).where(
            Hospital.id == department.hospital_id
        )
    )

    hospital = hospital_result.scalar_one_or_none()

    if hospital is None or not hospital.is_active:
        raise HTTPException(
            status_code=404,
            detail="Hospital not found or inactive"
        )

    # Check duplicate department name
    result = await db.execute(
        select(Department).where(
            Department.name == department.name,
            Department.hospital_id == department.hospital_id
        )
    )

    existing = result.scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Department already exists in this hospital"
        )

    new_department = Department(
        name=department.name,
        description=department.description,
        hospital_id=department.hospital_id,
        is_active=True,
    )

    try:
        db.add(new_department)
        await db.commit()
        await db.refresh(new_department)

    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Unable to create department. Check hospital and department details."
        )

    return new_department


# ============================================================
# GET ALL DEPARTMENTS
# Super Admin -> All hospitals
# Hospital Admin, Doctor, Nurse, Patient -> Own hospital
# Only active departments
# ============================================================

@router.get(
    "/",
    response_model=list[DepartmentResponse]
)
async def get_all_departments(
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    if current_user.role_id == 1:

        result = await db.execute(
            select(Department).where(
                Department.is_active == True
            )
        )

    elif current_user.role_id in [2, 3, 4, 8]:

        if current_user.hospital_id is None:
            raise HTTPException(
                status_code=403,
                detail="User is not assigned to a hospital"
            )

        result = await db.execute(
            select(Department).where(
                Department.hospital_id == current_user.hospital_id,
                Department.is_active == True
            )
        )

    else:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to view departments"
        )

    return result.scalars().all()


# ============================================================
# GET DEPARTMENT BY ID
# ============================================================

@router.get(
    "/{department_id}",
    response_model=DepartmentResponse
)
async def get_department(
    department_id: int,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):

    result = await db.execute(
        select(Department).where(
            Department.id == department_id,
            Department.is_active == True
        )
    )

    department = result.scalar_one_or_none()

    if department is None:
        raise HTTPException(
            status_code=404,
            detail="Department not found"
        )

    if current_user.role_id == 1:
        return department

    if current_user.role_id not in [2, 3, 4, 8]:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to view this department"
        )

    if current_user.hospital_id is None:
        raise HTTPException(
            status_code=403,
            detail="User is not assigned to a hospital"
        )

    if department.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only access departments from your hospital"
        )

    return department


# ============================================================
# UPDATE DEPARTMENT
# Super Admin -> Any hospital
# Hospital Admin -> Own hospital only
# ============================================================

@router.put(
    "/{department_id}",
    response_model=DepartmentResponse
)
async def update_department(
    department_id: int,
    department: DepartmentUpdate,
    db: DBSessionDep,
    current_user: User = Depends(require_department_admin),
):

    result = await db.execute(
        select(Department).where(
            Department.id == department_id,
            Department.is_active == True
        )
    )

    db_department = result.scalar_one_or_none()

    if db_department is None:
        raise HTTPException(
            status_code=404,
            detail="Department not found"
        )

    # Hospital Admin can update only own hospital
    if current_user.role_id == 2:
        if db_department.hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=403,
                detail="You can only update departments from your hospital"
            )

    # Department cannot be moved to another hospital
    if department.hospital_id != db_department.hospital_id:
        raise HTTPException(
            status_code=400,
            detail="Department hospital cannot be changed"
        )

    # Check duplicate name
    result = await db.execute(
        select(Department).where(
            Department.name == department.name,
            Department.hospital_id == db_department.hospital_id,
            Department.id != department_id
        )
    )

    existing = result.scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Department already exists in this hospital"
        )

    db_department.name = department.name
    db_department.description = department.description
    db_department.is_active = department.is_active

    try:
        await db.commit()
        await db.refresh(db_department)

    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Unable to update department. Check department details."
        )

    return db_department


# ============================================================
# DELETE DEPARTMENT
# Soft Delete
# Active Doctors / Nurses protection
# ============================================================

@router.delete(
    "/{department_id}"
)
async def delete_department(
    department_id: int,
    db: DBSessionDep,
    current_user: User = Depends(require_department_admin),
):

    result = await db.execute(
        select(Department).where(
            Department.id == department_id,
            Department.is_active == True
        )
    )

    department = result.scalar_one_or_none()

    if department is None:
        raise HTTPException(
            status_code=404,
            detail="Department not found"
        )

    # Hospital Admin can delete only own hospital
    if current_user.role_id == 2:
        if department.hospital_id != current_user.hospital_id:
            raise HTTPException(
                status_code=403,
                detail="You can only delete departments from your hospital"
            )

    # Check active doctors
    doctor_result = await db.execute(
        select(Doctor.id).where(
            Doctor.department_id == department_id,
            Doctor.is_active == True
        ).limit(1)
    )

    existing_doctor = doctor_result.scalar_one_or_none()

    if existing_doctor is not None:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete department. Active doctors are assigned to it."
        )

    # Check active nurses
    nurse_result = await db.execute(
        select(Nurse.id).where(
            Nurse.department_id == department_id,
            Nurse.is_active == True
        ).limit(1)
    )

    existing_nurse = nurse_result.scalar_one_or_none()

    if existing_nurse is not None:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete department. Active nurses are assigned to it."
        )

    # Soft delete
    department.is_active = False

    await db.commit()

    return {
        "message": "Department deleted successfully"
    }
