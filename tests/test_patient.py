
import pytest

from app.main import app
from app.core.auth import get_current_user
from app.models.user import User
from app.models.role import Role
from app.models.hospital import Hospital
from app.models.patient import Patient


# ============================================================
# HELPERS
# ============================================================

def set_authenticated_user(user):
    previous_override = app.dependency_overrides.get(get_current_user)

    async def override_current_user():
        return user

    app.dependency_overrides[get_current_user] = override_current_user
    return previous_override


def restore_authenticated_user(previous_override):
    if previous_override is None:
        app.dependency_overrides.pop(get_current_user, None)
    else:
        app.dependency_overrides[get_current_user] = previous_override


async def create_role(db_session, role_id, name):
    role = await db_session.get(Role, role_id)

    if role is None:
        role = Role(id=role_id, name=name)
        db_session.add(role)
        await db_session.flush()

    return role


async def create_hospital(db_session, suffix):
    hospital = Hospital(
        name=f"Patient Test Hospital {suffix}",
        email=f"patienthospital{suffix}@example.com",
        phone=f"900000{suffix:04d}",
        address="Test Address",
        city="Guntur",
        state="Andhra Pradesh",
        country="India",
        pincode="522001",
    )

    db_session.add(hospital)
    await db_session.flush()

    return hospital


async def create_user(db_session, suffix, role_id, hospital_id):
    user = User(
        username=f"patienttestuser{suffix}",
        email=f"patienttestuser{suffix}@example.com",
        password="test-password",
        role_id=role_id,
        hospital_id=hospital_id,
        is_active=True,
    )

    db_session.add(user)
    await db_session.flush()

    return user


async def create_patient(db_session, user, suffix):
    patient = Patient(
        user_id=user.id,
        blood_group="O+",
        date_of_birth="2004-11-27",
        gender="Female",
        address=f"Patient Address {suffix}",
        emergency_contact="9876543210",
        is_active=True,
    )

    db_session.add(patient)
    await db_session.flush()

    return patient


# ============================================================
# TEST 1: PATIENT CANNOT LIST ALL PATIENTS
# ============================================================

@pytest.mark.asyncio
async def test_patient_cannot_list_all_patients(api_client, db_session):
    await create_role(db_session, 8, "Patient")

    hospital = await create_hospital(db_session, 301)
    patient_user = await create_user(
        db_session, 301, 8, hospital.id
    )

    await create_patient(db_session, patient_user, 301)

    previous_override = set_authenticated_user(patient_user)

    try:
        response = await api_client.get("/api/patients/")
        assert response.status_code == 403
    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 2: PATIENT CAN VIEW OWN PROFILE
# ============================================================

@pytest.mark.asyncio
async def test_patient_can_view_own_profile(api_client, db_session):
    await create_role(db_session, 8, "Patient")

    hospital = await create_hospital(db_session, 302)
    patient_user = await create_user(
        db_session, 302, 8, hospital.id
    )
    patient = await create_patient(
        db_session, patient_user, 302
    )

    previous_override = set_authenticated_user(patient_user)

    try:
        response = await api_client.get("/api/patients/me")

        assert response.status_code == 200
        assert response.json()["id"] == patient.id
        assert response.json()["user_id"] == patient_user.id
    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 3: PATIENT CANNOT VIEW ANOTHER PATIENT PROFILE
# ============================================================

@pytest.mark.asyncio
async def test_patient_cannot_view_another_patient(
    api_client, db_session
):
    await create_role(db_session, 8, "Patient")

    hospital = await create_hospital(db_session, 303)

    patient_user1 = await create_user(
        db_session, 303, 8, hospital.id
    )
    patient_user2 = await create_user(
        db_session, 304, 8, hospital.id
    )

    await create_patient(db_session, patient_user1, 303)
    other_patient = await create_patient(
        db_session, patient_user2, 304
    )

    previous_override = set_authenticated_user(patient_user1)

    try:
        response = await api_client.get(
            f"/api/patients/{other_patient.id}"
        )

        assert response.status_code == 403
    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 4: HOSPITAL ADMIN CAN VIEW ONLY OWN HOSPITAL PATIENTS
# ============================================================

@pytest.mark.asyncio
async def test_hospital_admin_can_view_only_own_hospital_patients(
    api_client, db_session
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 8, "Patient")

    hospital1 = await create_hospital(db_session, 305)
    hospital2 = await create_hospital(db_session, 306)

    admin = await create_user(
        db_session, 305, 2, hospital1.id
    )

    patient_user1 = await create_user(
        db_session, 306, 8, hospital1.id
    )
    patient_user2 = await create_user(
        db_session, 307, 8, hospital2.id
    )

    patient1 = await create_patient(
        db_session, patient_user1, 305
    )
    patient2 = await create_patient(
        db_session, patient_user2, 306
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get("/api/patients/")

        assert response.status_code == 200

        returned_ids = {
            item["id"] for item in response.json()
        }

        assert patient1.id in returned_ids
        assert patient2.id not in returned_ids
    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 5: PATIENT CANNOT CHANGE BLOOD GROUP
# ============================================================

@pytest.mark.asyncio
async def test_patient_cannot_change_blood_group(
    api_client, db_session
):
    await create_role(db_session, 8, "Patient")

    hospital = await create_hospital(db_session, 307)
    patient_user = await create_user(
        db_session, 308, 8, hospital.id
    )
    patient = await create_patient(
        db_session, patient_user, 307
    )

    previous_override = set_authenticated_user(patient_user)

    try:
        response = await api_client.patch(
            f"/api/patients/{patient.id}",
            json={"blood_group": "AB+"},
        )

        assert response.status_code == 403

        await db_session.refresh(patient)
        assert patient.blood_group == "O+"
    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 6: PATIENT CAN UPDATE OWN ADDRESS
# ============================================================

@pytest.mark.asyncio
async def test_patient_can_update_own_address(
    api_client, db_session
):
    await create_role(db_session, 8, "Patient")

    hospital = await create_hospital(db_session, 308)
    patient_user = await create_user(
        db_session, 309, 8, hospital.id
    )
    patient = await create_patient(
        db_session, patient_user, 308
    )

    previous_override = set_authenticated_user(patient_user)

    try:
        response = await api_client.patch(
            f"/api/patients/{patient.id}",
            json={"address": "Updated Patient Address"},
        )

        assert response.status_code == 200
        assert response.json()["address"] == "Updated Patient Address"

        await db_session.refresh(patient)
        assert patient.address == "Updated Patient Address"
    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 7: INACTIVE PATIENT CANNOT UPDATE PROFILE
# ============================================================

@pytest.mark.asyncio
async def test_inactive_patient_cannot_update_profile(
    api_client, db_session
):
    await create_role(db_session, 8, "Patient")

    hospital = await create_hospital(db_session, 309)
    patient_user = await create_user(
        db_session, 310, 8, hospital.id
    )
    patient = await create_patient(
        db_session, patient_user, 309
    )

    patient.is_active = False
    await db_session.flush()

    previous_override = set_authenticated_user(patient_user)

    try:
        response = await api_client.patch(
            f"/api/patients/{patient.id}",
            json={"address": "New Address"},
        )

        assert response.status_code == 403
    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 8: INACTIVE USERS ARE EXCLUDED FROM PATIENT LIST
# ============================================================

@pytest.mark.asyncio
async def test_inactive_users_are_excluded_from_patient_list(
    api_client, db_session
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 8, "Patient")

    hospital = await create_hospital(db_session, 310)

    admin = await create_user(
        db_session, 311, 2, hospital.id
    )

    active_user = await create_user(
        db_session, 312, 8, hospital.id
    )
    inactive_user = await create_user(
        db_session, 313, 8, hospital.id
    )

    active_patient = await create_patient(
        db_session, active_user, 310
    )
    inactive_patient = await create_patient(
        db_session, inactive_user, 311
    )

    inactive_user.is_active = False
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get("/api/patients/")

        assert response.status_code == 200

        returned_ids = {
            item["id"] for item in response.json()
        }

        assert active_patient.id in returned_ids
        assert inactive_patient.id not in returned_ids
    finally:
        restore_authenticated_user(previous_override)
