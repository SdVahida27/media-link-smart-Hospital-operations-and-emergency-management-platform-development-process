
from datetime import timedelta
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy import select
from fastapi.security import OAuth2PasswordRequestForm

from app.core.auth import (
    get_current_user,
    require_super_admin,
    require_hospital_admin,
    require_doctor,
    require_patient,
)

from app.core.database import DBSessionDep
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)

from app.models.user import User
from app.schema.user import UserResponse
from app.schema.auth import (
    RegisterRequest,
    TokenResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
)


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


# ========================================================
# REGISTER
# ========================================================

@router.post("/register")
async def register(
    user: RegisterRequest,
    db: DBSessionDep
):
    result = await db.execute(
        select(User).where(User.email == user.email)
    )

    existing_user = result.scalar_one_or_none()

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    new_user = User(
        username=user.username,
        email=user.email,
        password=hash_password(user.password),
        slug=user.slug,
        first_name=user.first_name,
        last_name=user.last_name,
        phone=user.phone,
        role_id=user.role_id,
        hospital_id=user.hospital_id,
    )

    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    return {
        "message": "User registered successfully",
        "user_id": new_user.id
    }


# ========================================================
# LOGIN
# ========================================================

@router.post("/login", response_model=TokenResponse)
async def login(
    db: DBSessionDep,
    form_data: OAuth2PasswordRequestForm = Depends(),
):
    result = await db.execute(
        select(User).where(User.email == form_data.username)
    )

    db_user = result.scalar_one_or_none()

    if db_user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    if not verify_password(
        form_data.password,
        db_user.password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    if not db_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive user account"
        )

    access_token = create_access_token(
        data={"sub": db_user.email}
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer"
    )


# ========================================================
# CURRENT LOGGED-IN USER
# ========================================================

@router.get(
    "/me",
    response_model=UserResponse
)
async def get_me(
    current_user: User = Depends(get_current_user)
):
    return current_user


# ========================================================
# CHANGE PASSWORD
# ========================================================

@router.put("/change-password")
async def change_password(
    request: ChangePasswordRequest,
    db: DBSessionDep,
    current_user: User = Depends(get_current_user),
):
    if not verify_password(
        request.old_password,
        current_user.password
    ):
        raise HTTPException(
            status_code=400,
            detail="Old password is incorrect"
        )

    current_user.password = hash_password(
        request.new_password
    )

    # Invalidate any previously generated reset token
    current_user.reset_token_jti = None

    await db.commit()

    return {
        "message": "Password changed successfully"
    }


# ========================================================
# FORGOT PASSWORD
# ========================================================

@router.post("/forgot-password")
async def forgot_password(
    request: ForgotPasswordRequest,
    db: DBSessionDep,
):
    result = await db.execute(
        select(User).where(User.email == request.email)
    )

    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Email not found"
        )

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive user account"
        )

    # Generate unique token ID
    reset_jti = str(uuid4())

    # Save token ID in database
    user.reset_token_jti = reset_jti

    # Generate reset token valid for 10 minutes
    reset_token = create_access_token(
        data={
            "sub": user.email,
            "purpose": "reset_password",
            "jti": reset_jti
        },
        expires_delta=timedelta(minutes=10)
    )

    await db.commit()

    return {
        "message": "Reset token generated successfully",
        "reset_token": reset_token
    }


# ========================================================
# RESET PASSWORD
# ========================================================

@router.post("/reset-password")
async def reset_password(
    request: ResetPasswordRequest,
    db: DBSessionDep,
):
    payload = decode_access_token(request.token)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

    if payload.get("purpose") != "reset_password":
        raise HTTPException(
            status_code=401,
            detail="Invalid reset token"
        )

    email = payload.get("sub")
    token_jti = payload.get("jti")

    if not email or not token_jti:
        raise HTTPException(
            status_code=401,
            detail="Invalid reset token"
        )

    # Lock user row to prevent simultaneous token reuse
    result = await db.execute(
        select(User)
        .where(User.email == email)
        .with_for_update()
    )

    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Inactive user account"
        )

    # Verify one-time token ID
    if user.reset_token_jti != token_jti:
        raise HTTPException(
            status_code=401,
            detail="Reset token already used or invalid"
        )

    # Update password
    user.password = hash_password(
        request.new_password
    )

    # Invalidate token immediately
    user.reset_token_jti = None

    await db.commit()

    return {
        "message": "Password reset successfully"
    }


# ========================================================
# SUPER ADMIN DASHBOARD
# ========================================================

@router.get("/super-admin")
async def super_admin_dashboard(
    current_user: User = Depends(require_super_admin)
):
    return {
        "message": "Welcome Super Admin",
        "username": current_user.username
    }


# ========================================================
# HOSPITAL ADMIN DASHBOARD
# ========================================================

@router.get("/hospital-admin")
async def hospital_admin_dashboard(
    current_user: User = Depends(require_hospital_admin)
):
    return {
        "message": "Welcome Hospital Admin",
        "username": current_user.username
    }


# ========================================================
# DOCTOR DASHBOARD
# ========================================================

@router.get("/doctor")
async def doctor_dashboard(
    current_user: User = Depends(require_doctor)
):
    return {
        "message": "Welcome Doctor",
        "username": current_user.username
    }


# ========================================================
# PATIENT DASHBOARD
# ========================================================

@router.get("/patient")
async def patient_dashboard(
    current_user: User = Depends(require_patient)
):
    return {
        "message": "Welcome Patient",
        "username": current_user.username
    }
