
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.core.auth import get_current_user
from app.core.security import hash_password, verify_password
from app.models.user import User
from app.models.role import Role


# ============================================================
# UNIT TEST HELPERS
# ============================================================

class FakeResult:
    def __init__(self, user):
        self.user = user

    def scalar_one_or_none(self):
        return self.user


class FakeDB:
    def __init__(self, user):
        self.user = user

    async def execute(self, query):
        return FakeResult(self.user)


# ============================================================
# AUTHENTICATION UNIT TESTS
# ============================================================

@pytest.mark.asyncio
async def test_active_user_can_access(monkeypatch):
    user = SimpleNamespace(
        email="active@example.com",
        is_active=True,
        role_id=3,
    )

    db = FakeDB(user)

    monkeypatch.setattr(
        "app.core.auth.decode_access_token",
        lambda token: {"sub": "active@example.com"},
    )

    result = await get_current_user(
        token="valid-token",
        db=db,
    )

    assert result is user


@pytest.mark.asyncio
async def test_inactive_user_is_blocked(monkeypatch):
    user = SimpleNamespace(
        email="inactive@example.com",
        is_active=False,
        role_id=3,
    )

    db = FakeDB(user)

    monkeypatch.setattr(
        "app.core.auth.decode_access_token",
        lambda token: {"sub": "inactive@example.com"},
    )

    with pytest.raises(HTTPException) as exc:
        await get_current_user(
            token="valid-token",
            db=db,
        )

    assert exc.value.status_code == 403
    assert exc.value.detail == "Inactive user account"


@pytest.mark.asyncio
async def test_invalid_token_is_rejected(monkeypatch):
    monkeypatch.setattr(
        "app.core.auth.decode_access_token",
        lambda token: None,
    )

    with pytest.raises(HTTPException) as exc:
        await get_current_user(
            token="invalid-token",
            db=FakeDB(None),
        )

    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_missing_user_is_rejected(monkeypatch):
    monkeypatch.setattr(
        "app.core.auth.decode_access_token",
        lambda token: {"sub": "missing@example.com"},
    )

    with pytest.raises(HTTPException) as exc:
        await get_current_user(
            token="valid-token",
            db=FakeDB(None),
        )

    assert exc.value.status_code == 401
    assert exc.value.detail == "User not found"


@pytest.mark.asyncio
async def test_missing_token_subject_is_rejected(monkeypatch):
    monkeypatch.setattr(
        "app.core.auth.decode_access_token",
        lambda token: {},
    )

    with pytest.raises(HTTPException) as exc:
        await get_current_user(
            token="valid-token",
            db=FakeDB(None),
        )

    assert exc.value.status_code == 401
    assert exc.value.detail == "Invalid token payload"


# ============================================================
# LOGIN API TEST HELPER
# ============================================================

async def create_login_test_user(
    db_session,
    email,
    is_active=True,
):
    role = await db_session.get(Role, 3)

    if role is None:
        role = Role(
            id=3,
            name="Doctor",
        )
        db_session.add(role)
        await db_session.flush()

    user = User(
        username=email.split("@")[0],
        email=email,
        password=hash_password("Test@123"),
        role_id=3,
        hospital_id=None,
        is_active=is_active,
    )

    db_session.add(user)
    await db_session.flush()

    return user


# ============================================================
# LOGIN API TESTS
# ============================================================

@pytest.mark.asyncio
async def test_active_user_can_login(api_client, db_session):
    await create_login_test_user(
        db_session,
        "active_login@example.com",
        is_active=True,
    )

    response = await api_client.post(
        "/api/auth/login",
        data={
            "username": "active_login@example.com",
            "password": "Test@123",
        },
    )

    assert response.status_code == 200
    assert "access_token" in response.json()
    assert response.json()["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_inactive_user_cannot_login(api_client, db_session):
    await create_login_test_user(
        db_session,
        "inactive_login@example.com",
        is_active=False,
    )

    response = await api_client.post(
        "/api/auth/login",
        data={
            "username": "inactive_login@example.com",
            "password": "Test@123",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Inactive user account"


@pytest.mark.asyncio
async def test_login_rejects_wrong_password(api_client, db_session):
    await create_login_test_user(
        db_session,
        "wrong_password@example.com",
        is_active=True,
    )

    response = await api_client.post(
        "/api/auth/login",
        data={
            "username": "wrong_password@example.com",
            "password": "Wrong@123",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"

# ============================================================
# ONE-TIME PASSWORD RESET TESTS
# ============================================================

@pytest.mark.asyncio
async def test_forgot_password_generates_and_saves_reset_token(
    api_client,
    db_session,
):
    user = await create_login_test_user(
        db_session,
        "reset_token@example.com",
        is_active=True,
    )

    response = await api_client.post(
        "/api/auth/forgot-password",
        json={"email": "reset_token@example.com"},
    )

    assert response.status_code == 200

    data = response.json()

    assert "reset_token" in data
    assert data["reset_token"]

    await db_session.refresh(user)

    assert user.reset_token_jti is not None
    assert len(user.reset_token_jti) == 36


@pytest.mark.asyncio
async def test_valid_reset_token_resets_password_and_clears_jti(
    api_client,
    db_session,
):
    user = await create_login_test_user(
        db_session,
        "valid_reset@example.com",
        is_active=True,
    )

    old_password = user.password

    forgot_response = await api_client.post(
        "/api/auth/forgot-password",
        json={"email": "valid_reset@example.com"},
    )

    assert forgot_response.status_code == 200

    reset_token = forgot_response.json()["reset_token"]

    reset_response = await api_client.post(
        "/api/auth/reset-password",
        json={
            "token": reset_token,
            "new_password": "NewPassword@123",
        },
    )

    assert reset_response.status_code == 200
    assert reset_response.json()["message"] == "Password reset successfully"

    await db_session.refresh(user)

    assert user.reset_token_jti is None
    assert user.password != old_password
    assert verify_password("NewPassword@123", user.password)


@pytest.mark.asyncio
async def test_reset_token_cannot_be_reused(
    api_client,
    db_session,
):
    await create_login_test_user(
        db_session,
        "reuse_reset@example.com",
        is_active=True,
    )

    forgot_response = await api_client.post(
        "/api/auth/forgot-password",
        json={"email": "reuse_reset@example.com"},
    )

    assert forgot_response.status_code == 200

    reset_token = forgot_response.json()["reset_token"]

    first_reset = await api_client.post(
        "/api/auth/reset-password",
        json={
            "token": reset_token,
            "new_password": "FirstNew@123",
        },
    )

    assert first_reset.status_code == 200

    second_reset = await api_client.post(
        "/api/auth/reset-password",
        json={
            "token": reset_token,
            "new_password": "SecondNew@123",
        },
    )

    assert second_reset.status_code == 401
    assert second_reset.json()["detail"] == (
        "Reset token already used or invalid"
    )


@pytest.mark.asyncio
async def test_new_reset_token_invalidates_previous_token(
    api_client,
    db_session,
):
    await create_login_test_user(
        db_session,
        "old_token@example.com",
        is_active=True,
    )

    first_response = await api_client.post(
        "/api/auth/forgot-password",
        json={"email": "old_token@example.com"},
    )

    assert first_response.status_code == 200

    old_token = first_response.json()["reset_token"]

    second_response = await api_client.post(
        "/api/auth/forgot-password",
        json={"email": "old_token@example.com"},
    )

    assert second_response.status_code == 200

    new_token = second_response.json()["reset_token"]

    assert old_token != new_token

    old_reset = await api_client.post(
        "/api/auth/reset-password",
        json={
            "token": old_token,
            "new_password": "OldToken@123",
        },
    )

    assert old_reset.status_code == 401

    new_reset = await api_client.post(
        "/api/auth/reset-password",
        json={
            "token": new_token,
            "new_password": "NewToken@123",
        },
    )

    assert new_reset.status_code == 200

