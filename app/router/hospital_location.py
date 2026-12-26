from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.core.auth import get_current_user
from app.core.database import DBSessionDep

from app.models.user import User
from app.models.hospital_location import HospitalLocation

from app.schema.hospital_location import (
    HospitalLocationCreate,
    HospitalLocationUpdate,
    HospitalLocationResponse,
)


router = APIRouter(
    prefix="/api/hospital-locations",
    tags=["Hospital Indoor Navigation"],
)


@router.post(
    "/",
    response_model=HospitalLocationResponse
)
async def create_hospital_location(
    location: HospitalLocationCreate,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    # Only Hospital Admin
    if current_user.role_id != 2:
        raise HTTPException(
            status_code=403,
            detail="Only Hospital Admin can create hospital locations"
        )

    # Hospital isolation
    if location.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only create locations for your own hospital"
        )

    # Validate floor
    if location.floor_number is not None and location.floor_number < 0:
        raise HTTPException(
            status_code=400,
            detail="Floor number cannot be negative"
        )

    # Create location
    new_location = HospitalLocation(
        hospital_id=location.hospital_id,
        name=location.name,
        location_type=location.location_type,
        floor_number=location.floor_number,
        room_number=location.room_number,
        description=location.description,
        x_coordinate=location.x_coordinate,
        y_coordinate=location.y_coordinate,
        is_active=True,
    )

    db.add(new_location)

    await db.commit()
    await db.refresh(new_location)

    return new_location


@router.get(
    "/",
    response_model=list[HospitalLocationResponse]
)
async def get_hospital_locations(
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    # Super Admin can see all hospitals
    if current_user.role_id == 1:
        result = await db.execute(
            select(HospitalLocation)
            .where(
                HospitalLocation.is_active == True
            )
            .order_by(
                HospitalLocation.floor_number,
                HospitalLocation.id
            )
        )

        return result.scalars().all()

    # All other users see only their hospital
    if current_user.hospital_id is None:
        raise HTTPException(
            status_code=400,
            detail="User is not assigned to a hospital"
        )

    result = await db.execute(
        select(HospitalLocation)
        .where(
            HospitalLocation.hospital_id == current_user.hospital_id,
            HospitalLocation.is_active == True
        )
        .order_by(
            HospitalLocation.floor_number,
            HospitalLocation.id
        )
    )

    return result.scalars().all()


@router.get(
    "/{location_id}",
    response_model=HospitalLocationResponse
)
async def get_hospital_location(
    location_id: int,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(HospitalLocation)
        .where(
            HospitalLocation.id == location_id,
            HospitalLocation.is_active == True
        )
    )

    location = result.scalar_one_or_none()

    if location is None:
        raise HTTPException(
            status_code=404,
            detail="Hospital location not found"
        )

    # Super Admin can access any hospital
    if current_user.role_id == 1:
        return location

    # Hospital isolation
    if location.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only access locations from your own hospital"
        )

    return location


@router.put(
    "/{location_id}",
    response_model=HospitalLocationResponse
)
async def update_hospital_location(
    location_id: int,
    location_data: HospitalLocationUpdate,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    # Only Hospital Admin
    if current_user.role_id != 2:
        raise HTTPException(
            status_code=403,
            detail="Only Hospital Admin can update hospital locations"
        )

    result = await db.execute(
        select(HospitalLocation)
        .where(
            HospitalLocation.id == location_id,
            HospitalLocation.is_active == True
        )
    )

    location = result.scalar_one_or_none()

    if location is None:
        raise HTTPException(
            status_code=404,
            detail="Hospital location not found"
        )

    # Hospital isolation
    if location.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only update locations from your own hospital"
        )

    if (
        location_data.floor_number is not None
        and location_data.floor_number < 0
    ):
        raise HTTPException(
            status_code=400,
            detail="Floor number cannot be negative"
        )

    update_data = location_data.model_dump(
        exclude_unset=True
    )

    for field, value in update_data.items():
        setattr(location, field, value)

    await db.commit()
    await db.refresh(location)

    return location


@router.delete(
    "/{location_id}"
)
async def delete_hospital_location(
    location_id: int,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    # Only Hospital Admin
    if current_user.role_id != 2:
        raise HTTPException(
            status_code=403,
            detail="Only Hospital Admin can delete hospital locations"
        )

    result = await db.execute(
        select(HospitalLocation)
        .where(
            HospitalLocation.id == location_id,
            HospitalLocation.is_active == True
        )
    )

    location = result.scalar_one_or_none()

    if location is None:
        raise HTTPException(
            status_code=404,
            detail="Hospital location not found"
        )

    # Hospital isolation
    if location.hospital_id != current_user.hospital_id:
        raise HTTPException(
            status_code=403,
            detail="You can only delete locations from your own hospital"
        )

    location.is_active = False

    await db.commit()

    return {
        "message": "Hospital location deleted successfully"
    }