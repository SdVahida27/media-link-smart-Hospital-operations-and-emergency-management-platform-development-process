
from datetime import date, timedelta

import pytest
from types import SimpleNamespace

from app.main import app
from app.core.auth import get_current_user


@pytest.mark.asyncio
async def test_doctor_cannot_create_reorder_request(api_client):

    test_user = SimpleNamespace(
        id=999,
        role_id=3,
        hospital_id=2,
        is_active=True,
    )

    previous_override = app.dependency_overrides.get(
        get_current_user
    )

    async def override_current_user():
        return test_user

    app.dependency_overrides[get_current_user] = override_current_user

    try:
        response = await api_client.post(
            "/api/medicine-reorder/",
            json={
                "medicine_id": 1,
                "requested_quantity": 20,
                "reason": "Low stock",
                "requested_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 403
        assert response.json()["detail"] == (
            "Only Hospital Admin or Pharmacist can manage reorder requests"
        )

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_override


@pytest.mark.asyncio
async def test_inactive_user_cannot_create_reorder_request(api_client):

    test_user = SimpleNamespace(
        id=999,
        role_id=2,
        hospital_id=2,
        is_active=False,
    )

    previous_override = app.dependency_overrides.get(
        get_current_user
    )

    async def override_current_user():
        return test_user

    app.dependency_overrides[get_current_user] = override_current_user

    try:
        response = await api_client.post(
            "/api/medicine-reorder/",
            json={
                "medicine_id": 1,
                "requested_quantity": 20,
                "reason": "Low stock",
                "requested_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 403
        assert response.json()["detail"] == (
            "Inactive users cannot manage reorder requests"
        )

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_override


@pytest.mark.asyncio
async def test_pharmacist_without_active_profile_cannot_create_reorder_request(api_client):

    test_user = SimpleNamespace(
        id=999,
        role_id=7,
        hospital_id=2,
        is_active=True,
    )

    previous_override = app.dependency_overrides.get(
        get_current_user
    )

    async def override_current_user():
        return test_user

    app.dependency_overrides[get_current_user] = override_current_user

    try:
        response = await api_client.post(
            "/api/medicine-reorder/",
            json={
                "medicine_id": 1,
                "requested_quantity": 20,
                "reason": "Low stock",
                "requested_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 403
        assert response.json()["detail"] == (
            "Active Pharmacist profile not found"
        )

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_override


@pytest.mark.asyncio
async def test_admin_without_hospital_cannot_create_reorder_request(api_client):

    test_user = SimpleNamespace(
        id=999,
        role_id=2,
        hospital_id=None,
        is_active=True,
    )

    previous_override = app.dependency_overrides.get(
        get_current_user
    )

    async def override_current_user():
        return test_user

    app.dependency_overrides[get_current_user] = override_current_user

    try:
        response = await api_client.post(
            "/api/medicine-reorder/",
            json={
                "medicine_id": 1,
                "requested_quantity": 20,
                "reason": "Low stock",
                "requested_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 403
        assert response.json()["detail"] == (
            "You are not assigned to a hospital"
        )

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_override


@pytest.mark.asyncio
async def test_reorder_request_rejects_zero_quantity(api_client):

    test_user = SimpleNamespace(
        id=999,
        role_id=2,
        hospital_id=2,
        is_active=True,
    )

    previous_override = app.dependency_overrides.get(
        get_current_user
    )

    async def override_current_user():
        return test_user

    app.dependency_overrides[get_current_user] = override_current_user

    try:
        response = await api_client.post(
            "/api/medicine-reorder/",
            json={
                "medicine_id": 1,
                "requested_quantity": 0,
                "reason": "Low stock",
                "requested_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 400

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_override


@pytest.mark.asyncio
async def test_reorder_request_rejects_future_date(api_client):

    test_user = SimpleNamespace(
        id=999,
        role_id=2,
        hospital_id=2,
        is_active=True,
    )

    previous_override = app.dependency_overrides.get(
        get_current_user
    )

    async def override_current_user():
        return test_user

    app.dependency_overrides[get_current_user] = override_current_user

    try:
        response = await api_client.post(
            "/api/medicine-reorder/",
            json={
                "medicine_id": 1,
                "requested_quantity": 20,
                "reason": "Low stock",
                "requested_date": (
                    date.today() + timedelta(days=1)
                ).isoformat(),
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == (
            "Requested date cannot be in the future"
        )

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_override


@pytest.mark.asyncio
async def test_reorder_request_rejects_negative_quantity(api_client):

    test_user = SimpleNamespace(
        id=999,
        role_id=2,
        hospital_id=2,
        is_active=True,
    )

    previous_override = app.dependency_overrides.get(
        get_current_user
    )

    async def override_current_user():
        return test_user

    app.dependency_overrides[get_current_user] = override_current_user

    try:
        response = await api_client.post(
            "/api/medicine-reorder/",
            json={
                "medicine_id": 1,
                "requested_quantity": -10,
                "reason": "Low stock",
                "requested_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 400

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_override
