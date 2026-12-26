
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func

from app.core.auth import get_current_user
from app.core.database import DBSessionDep

from app.models.notification import Notification
from app.models.pharmacist import Pharmacist
from app.models.user import User

from app.schema.notification import NotificationResponse


router = APIRouter(
    prefix="/api/notifications",
    tags=["Notifications"],
)


# ============================================================
# COMMON VALIDATION
# ============================================================

async def validate_notification_user(
    db,
    current_user: User,
):
    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive users cannot access notifications"
        )

    if current_user.role_id not in [2, 7]:
        raise HTTPException(
            status_code=403,
            detail="Only Hospital Admin or Pharmacist can access notifications"
        )

    if current_user.hospital_id is None:
        raise HTTPException(
            status_code=403,
            detail="You are not assigned to a hospital"
        )

    if current_user.role_id == 7:
        result = await db.execute(
            select(Pharmacist).where(
                Pharmacist.user_id == current_user.id,
                Pharmacist.is_active == True
            )
        )

        pharmacist = result.scalar_one_or_none()

        if pharmacist is None:
            raise HTTPException(
                status_code=403,
                detail="Active Pharmacist profile not found"
            )


# ============================================================
# GET MY NOTIFICATIONS
# ============================================================

@router.get(
    "/",
    response_model=list[NotificationResponse]
)
async def get_my_notifications(
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    await validate_notification_user(db, current_user)

    result = await db.execute(
        select(Notification)
        .where(
            Notification.user_id == current_user.id,
            Notification.hospital_id == current_user.hospital_id
        )
        .order_by(Notification.created_at.desc())
    )

    return result.scalars().all()


# ============================================================
# GET UNREAD NOTIFICATION COUNT
# ============================================================

@router.get("/unread-count")
async def get_unread_notification_count(
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    await validate_notification_user(db, current_user)

    result = await db.execute(
        select(func.count(Notification.id))
        .where(
            Notification.user_id == current_user.id,
            Notification.hospital_id == current_user.hospital_id,
            Notification.is_read == False
        )
    )

    count = result.scalar_one()

    return {
        "unread_count": count
    }


# ============================================================
# MARK NOTIFICATION AS READ
# ============================================================

@router.patch(
    "/{notification_id}/read",
    response_model=NotificationResponse
)
async def mark_notification_as_read(
    notification_id: int,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    await validate_notification_user(db, current_user)

    result = await db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == current_user.id,
            Notification.hospital_id == current_user.hospital_id
        )
    )

    notification = result.scalar_one_or_none()

    if notification is None:
        raise HTTPException(
            status_code=404,
            detail="Notification not found"
        )

    notification.is_read = True

    try:
        await db.commit()
        await db.refresh(notification)

        return notification

    except Exception:
        await db.rollback()
        raise
