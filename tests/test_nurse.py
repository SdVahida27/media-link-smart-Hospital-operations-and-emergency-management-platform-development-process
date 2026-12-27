
import pytest
import uuid

from app.main import app
from app.core.auth import get_current_user

from app.models.user import User
from app.models.role import Role
from app.models.hospital import Hospital
from app.models.department import Department
from app.models.nurse import Nurse


# ============================================================
# AUTHENTICATION HELPERS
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


# ============================================================
# DATABASE HELPERS
# ============================================================

async def create_role(db_session, role_id, name):
    role = await db_session.get(Role, role_id)

    if role is None:
        role = Role(id=role_id, name=name)
        db_session.add(role)
        await db_session.flush()

    return role


async def create_hospital(db_session, suffix):
    unique_id = uuid.uuid4().hex[:8]

    hospital = Hospital(
        name=f"Test Hospital {suffix}_{unique_id}",
        email=f"hospital{suffix}_{unique_id}@example.com",
        phone=f"9{uuid.uuid4().int % 10000000000:010d}",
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
    unique_id = uuid.uuid4().hex[:8]

    user = User(
        username=f"nurse_test_user{suffix}_{unique_id}",
        email=f"nurse_test{suffix}_{unique_id}@example.com",
        password="test-password",
        role_id=role_id,
        hospital_id=hospital_id,
        is_active=True,
    )

    db_session.add(user)
    await db_session.flush()

    return user


async def create_department(db_session, hospital, suffix, is_active=True):
    department = Department(
        name=f"Department {suffix}",
        description="Nurse test department",
        hospital_id=hospital.id,
        is_active=is_active,
    )

    db_session.add(department)
    await db_session.flush()

    return department


async def create_nurse(db_session, hospital, suffix, is_active=True):
    await create_role(db_session, 4, "Nurse")

    department = await create_department(
        db_session,
        hospital,
        suffix,
    )

    nurse_user = await create_user(
        db_session,
        suffix,
        4,
        hospital.id,
    )

    nurse = Nurse(
        user_id=nurse_user.id,
        department_id=department.id,
        qualification="B.Sc Nursing",
        experience=3,
        is_active=is_active,
    )

    db_session.add(nurse)
    await db_session.flush()

    return nurse, nurse_user, department


# ============================================================
# TEST 1: HOSPITAL ADMIN CAN CREATE NURSE
# ============================================================

@pytest.mark.asyncio
async def test_hospital_admin_can_create_nurse(api_client, db_session):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 201)

    admin = await create_user(db_session, 201, 2, hospital.id)
    nurse_user = await create_user(db_session, 202, 4, hospital.id)

    department = await create_department(db_session, hospital, 201)

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/nurses/",
            json={
                "user_id": nurse_user.id,
                "department_id": department.id,
                "qualification": "B.Sc Nursing",
                "experience": 3,
            },
        )

        assert response.status_code == 200
        assert response.json()["user_id"] == nurse_user.id
        assert response.json()["department_id"] == department.id
        assert response.json()["qualification"] == "B.Sc Nursing"
        assert response.json()["experience"] == 3
        assert response.json()["is_active"] is True

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 2: DUPLICATE NURSE PROFILE MUST BE REJECTED
# ============================================================

@pytest.mark.asyncio
async def test_duplicate_nurse_profile_rejected(api_client, db_session):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 203)

    admin = await create_user(db_session, 203, 2, hospital.id)

    nurse, nurse_user, department = await create_nurse(
        db_session, hospital, 204
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/nurses/",
            json={
                "user_id": nurse_user.id,
                "department_id": department.id,
                "qualification": "B.Sc Nursing",
                "experience": 4,
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == "Nurse profile already exists"

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 3: NON-NURSE USER CANNOT CREATE NURSE PROFILE
# ============================================================

@pytest.mark.asyncio
async def test_non_nurse_user_cannot_create_nurse_profile(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 205)

    admin = await create_user(db_session, 205, 2, hospital.id)
    doctor_user = await create_user(db_session, 206, 3, hospital.id)

    department = await create_department(db_session, hospital, 205)

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/nurses/",
            json={
                "user_id": doctor_user.id,
                "department_id": department.id,
                "qualification": "B.Sc Nursing",
                "experience": 2,
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == "Selected user is not a Nurse"

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 4: ADMIN CANNOT CREATE NURSE FOR OTHER HOSPITAL
# ============================================================

@pytest.mark.asyncio
async def test_admin_cannot_create_nurse_for_other_hospital(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital_one = await create_hospital(db_session, 207)
    hospital_two = await create_hospital(db_session, 208)

    admin = await create_user(db_session, 207, 2, hospital_one.id)
    nurse_user = await create_user(db_session, 208, 4, hospital_two.id)

    department = await create_department(db_session, hospital_one, 207)

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/nurses/",
            json={
                "user_id": nurse_user.id,
                "department_id": department.id,
                "qualification": "B.Sc Nursing",
                "experience": 2,
            },
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 5: INACTIVE DEPARTMENT CANNOT BE ASSIGNED
# ============================================================

@pytest.mark.asyncio
async def test_cannot_assign_nurse_to_inactive_department(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 209)

    admin = await create_user(db_session, 209, 2, hospital.id)
    nurse_user = await create_user(db_session, 210, 4, hospital.id)

    department = await create_department(
        db_session,
        hospital,
        209,
        is_active=False,
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/nurses/",
            json={
                "user_id": nurse_user.id,
                "department_id": department.id,
                "qualification": "B.Sc Nursing",
                "experience": 2,
            },
        )

        assert response.status_code == 400

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 6: NURSE CAN VIEW OWN PROFILE
# ============================================================

@pytest.mark.asyncio
async def test_nurse_can_view_own_profile(api_client, db_session):
    hospital = await create_hospital(db_session, 211)

    nurse, nurse_user, department = await create_nurse(
        db_session,
        hospital,
        211,
    )

    previous_override = set_authenticated_user(nurse_user)

    try:
        response = await api_client.get("/api/nurses/my-profile")

        assert response.status_code == 200
        assert response.json()["user_id"] == nurse_user.id
        assert response.json()["nurse_id"] == nurse.id
        assert response.json()["hospital_id"] == nurse_user.hospital_id

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 7: NURSE WITHOUT PROFILE GETS 404
# ============================================================

@pytest.mark.asyncio
async def test_nurse_without_profile_gets_404(api_client, db_session):
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 212)

    nurse_user = await create_user(db_session, 212, 4, hospital.id)

    previous_override = set_authenticated_user(nurse_user)

    try:
        response = await api_client.get("/api/nurses/my-profile")

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 8: USER CANNOT VIEW NURSE FROM OTHER HOSPITAL
# ============================================================

@pytest.mark.asyncio
async def test_user_cannot_view_other_hospital_nurse(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital_one = await create_hospital(db_session, 213)
    hospital_two = await create_hospital(db_session, 214)

    admin = await create_user(db_session, 213, 2, hospital_one.id)

    nurse, nurse_user, department = await create_nurse(
        db_session, hospital_two, 214
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get(f"/api/nurses/{nurse.id}")

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 9: NURSE LIST RETURNS ONLY ACTIVE NURSES
# ============================================================

@pytest.mark.asyncio
async def test_nurse_list_returns_only_active_nurses(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 215)

    admin = await create_user(db_session, 215, 2, hospital.id)

    active_nurse, _, _ = await create_nurse(
        db_session, hospital, 215, is_active=True
    )

    inactive_nurse, _, _ = await create_nurse(
        db_session, hospital, 216, is_active=False
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get("/api/nurses/")

        assert response.status_code == 200

        nurse_ids = [item["id"] for item in response.json()]

        assert active_nurse.id in nurse_ids
        assert inactive_nurse.id not in nurse_ids

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 10: ADMIN CAN UPDATE OWN HOSPITAL NURSE
# ============================================================

@pytest.mark.asyncio
async def test_hospital_admin_can_update_own_nurse(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 217)

    admin = await create_user(db_session, 217, 2, hospital.id)

    nurse, nurse_user, department = await create_nurse(
        db_session, hospital, 218
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.put(
            f"/api/nurses/{nurse.id}",
            json={
                "department_id": department.id,
                "qualification": "M.Sc Nursing",
                "experience": 5,
                "is_active": True,
            },
        )

        assert response.status_code == 200
        assert response.json()["qualification"] == "M.Sc Nursing"
        assert response.json()["experience"] == 5
        assert response.json()["is_active"] is True

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 11: ADMIN CANNOT UPDATE OTHER HOSPITAL NURSE
# ============================================================

@pytest.mark.asyncio
async def test_admin_cannot_update_other_hospital_nurse(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital_one = await create_hospital(db_session, 219)
    hospital_two = await create_hospital(db_session, 220)

    admin = await create_user(db_session, 219, 2, hospital_one.id)

    nurse, nurse_user, department = await create_nurse(
        db_session, hospital_two, 220
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.put(
            f"/api/nurses/{nurse.id}",
            json={
                "department_id": department.id,
                "qualification": "M.Sc Nursing",
                "experience": 5,
                "is_active": True,
            },
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 12: HOSPITAL ADMIN CAN SOFT DELETE NURSE
# ============================================================

@pytest.mark.asyncio
async def test_hospital_admin_can_soft_delete_nurse(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 221)

    admin = await create_user(db_session, 221, 2, hospital.id)

    nurse, nurse_user, department = await create_nurse(
        db_session, hospital, 221
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.delete(f"/api/nurses/{nurse.id}")

        assert response.status_code == 200
        assert response.json()["message"] == "Nurse deleted successfully"

        await db_session.refresh(nurse)
        assert nurse.is_active is False

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 13: DELETING ALREADY INACTIVE NURSE IS REJECTED
# ============================================================

@pytest.mark.asyncio
async def test_cannot_delete_already_inactive_nurse(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 222)

    admin = await create_user(db_session, 222, 2, hospital.id)

    nurse, nurse_user, department = await create_nurse(
        db_session,
        hospital,
        222,
        is_active=False,
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.delete(f"/api/nurses/{nurse.id}")

        assert response.status_code == 400
        assert response.json()["detail"] == "Nurse is already inactive"

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 14: PATIENT CANNOT ACCESS NURSE LIST
# ============================================================

@pytest.mark.asyncio
async def test_patient_cannot_access_nurse_list(api_client, db_session):
    await create_role(db_session, 8, "Patient")

    hospital = await create_hospital(db_session, 223)

    patient = await create_user(db_session, 223, 8, hospital.id)

    previous_override = set_authenticated_user(patient)

    try:
        response = await api_client.get("/api/nurses/")

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous_override)

# ============================================================
# TEST 15: NEGATIVE EXPERIENCE REJECTED
# ============================================================

def test_nurse_negative_experience_rejected():
    from app.schema.nurse import NurseCreate
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        NurseCreate(
            user_id=1,
            department_id=1,
            qualification="B.Sc Nursing",
            experience=-1,
        )


# ============================================================
# TEST 16: EXPERIENCE ABOVE 60 REJECTED
# ============================================================

def test_nurse_experience_above_limit_rejected():
    from app.schema.nurse import NurseCreate
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        NurseCreate(
            user_id=1,
            department_id=1,
            qualification="B.Sc Nursing",
            experience=61,
        )


# ============================================================
# TEST 17: EMPTY QUALIFICATION REJECTED
# ============================================================

def test_nurse_empty_qualification_rejected():
    from app.schema.nurse import NurseCreate
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        NurseCreate(
            user_id=1,
            department_id=1,
            qualification="   ",
            experience=2,
        )


# ============================================================
# TEST 18: QUALIFICATION ABOVE 100 CHARACTERS REJECTED
# ============================================================

def test_nurse_long_qualification_rejected():
    from app.schema.nurse import NurseCreate
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        NurseCreate(
            user_id=1,
            department_id=1,
            qualification="A" * 101,
            experience=2,
        )


# ============================================================
# TEST 19: EXTRA FIELDS REJECTED
# ============================================================

def test_nurse_extra_fields_rejected():
    from app.schema.nurse import NurseCreate
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        NurseCreate(
            user_id=1,
            department_id=1,
            qualification="B.Sc Nursing",
            experience=2,
            unknown_field="not allowed",
        )


# ============================================================
# TEST 20: ZERO DEPARTMENT ID REJECTED
# ============================================================

def test_nurse_invalid_department_id_rejected():
    from app.schema.nurse import NurseCreate
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        NurseCreate(
            user_id=1,
            department_id=0,
            qualification="B.Sc Nursing",
            experience=2,
        )

# ============================================================
# TEST 21: INACTIVE USER CANNOT GET NURSE PROFILE
# ============================================================

@pytest.mark.asyncio
async def test_inactive_user_cannot_view_own_nurse_profile(
    api_client,
    db_session,
):
    hospital = await create_hospital(db_session, 224)

    nurse, nurse_user, department = await create_nurse(
        db_session,
        hospital,
        224,
    )

    nurse_user.is_active = False
    await db_session.flush()

    previous_override = set_authenticated_user(nurse_user)

    try:
        response = await api_client.get("/api/nurses/my-profile")

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 22: INACTIVE USER CANNOT GET NURSE PROFILE BY ID
# ============================================================

@pytest.mark.asyncio
async def test_inactive_nurse_user_profile_not_visible(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 225)

    admin = await create_user(db_session, 225, 2, hospital.id)

    nurse, nurse_user, department = await create_nurse(
        db_session,
        hospital,
        225,
    )

    nurse_user.is_active = False
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get(
            f"/api/nurses/{nurse.id}"
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 23: INACTIVE NURSE CANNOT BE UPDATED
# ============================================================

@pytest.mark.asyncio
async def test_inactive_nurse_cannot_be_updated(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 226)

    admin = await create_user(db_session, 226, 2, hospital.id)

    nurse, nurse_user, department = await create_nurse(
        db_session,
        hospital,
        226,
        is_active=False,
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.put(
            f"/api/nurses/{nurse.id}",
            json={
                "department_id": department.id,
                "qualification": "M.Sc Nursing",
                "experience": 5,
                "is_active": True,
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == "Cannot update an inactive nurse"

    finally:
        restore_authenticated_user(previous_override)
# TEST 24: INACTIVE USER CANNOT BE CREATED AS NURSE

@pytest.mark.asyncio
async def test_inactive_user_cannot_create_nurse(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 227)

    admin = await create_user(db_session, 227, 2, hospital.id)
    nurse_user = await create_user(db_session, 228, 4, hospital.id)

    nurse_user.is_active = False

    department = await create_department(
        db_session, hospital, 227
    )

    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/nurses/",
            json={
                "user_id": nurse_user.id,
                "department_id": department.id,
                "qualification": "B.Sc Nursing",
                "experience": 2,
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == (
            "Cannot create a nurse profile for an inactive user"
        )

    finally:
        restore_authenticated_user(previous_override)
# TEST 25: ADMIN CANNOT ASSIGN NURSE TO OTHER HOSPITAL DEPARTMENT

@pytest.mark.asyncio
async def test_admin_cannot_assign_nurse_to_other_hospital_department(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital_one = await create_hospital(db_session, 229)
    hospital_two = await create_hospital(db_session, 230)

    admin = await create_user(db_session, 229, 2, hospital_one.id)
    nurse_user = await create_user(db_session, 230, 4, hospital_one.id)

    department = await create_department(
        db_session, hospital_two, 230
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/nurses/",
            json={
                "user_id": nurse_user.id,
                "department_id": department.id,
                "qualification": "B.Sc Nursing",
                "experience": 2,
            },
        )

        assert response.status_code == 403
        assert response.json()["detail"] == (
            "You can only assign nurses to departments from your hospital"
        )

    finally:
        restore_authenticated_user(previous_override)
# TEST 26: ADMIN CANNOT UPDATE NURSE WITH INACTIVE DEPARTMENT

@pytest.mark.asyncio
async def test_admin_cannot_update_nurse_with_inactive_department(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 231)

    admin = await create_user(db_session, 231, 2, hospital.id)

    nurse, nurse_user, department = await create_nurse(
        db_session, hospital, 231
    )

    inactive_department = await create_department(
        db_session,
        hospital,
        232,
        is_active=False,
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.put(
            f"/api/nurses/{nurse.id}",
            json={
                "department_id": inactive_department.id,
                "qualification": "M.Sc Nursing",
                "experience": 5,
                "is_active": True,
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == (
            "Cannot assign nurse to an inactive department"
        )

    finally:
        restore_authenticated_user(previous_override)
# TEST 27: HOSPITAL ADMIN CAN ONLY LIST OWN HOSPITAL NURSES

@pytest.mark.asyncio
async def test_nurse_list_is_restricted_to_own_hospital(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital_one = await create_hospital(db_session, 233)
    hospital_two = await create_hospital(db_session, 234)

    admin = await create_user(db_session, 233, 2, hospital_one.id)

    own_nurse, _, _ = await create_nurse(
        db_session, hospital_one, 233
    )

    other_nurse, _, _ = await create_nurse(
        db_session, hospital_two, 234
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get("/api/nurses/")

        assert response.status_code == 200

        nurse_ids = [item["id"] for item in response.json()]

        assert own_nurse.id in nurse_ids
        assert other_nurse.id not in nurse_ids

    finally:
        restore_authenticated_user(previous_override)
# TEST 28: PATIENT CANNOT UPDATE OR DELETE NURSE

@pytest.mark.asyncio
async def test_patient_cannot_update_or_delete_nurse(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")
    await create_role(db_session, 8, "Patient")

    hospital = await create_hospital(db_session, 235)

    patient = await create_user(
        db_session, 235, 8, hospital.id
    )

    nurse, nurse_user, department = await create_nurse(
        db_session, hospital, 235
    )

    previous_override = set_authenticated_user(patient)

    try:
        update_response = await api_client.put(
            f"/api/nurses/{nurse.id}",
            json={
                "department_id": department.id,
                "qualification": "M.Sc Nursing",
                "experience": 5,
                "is_active": True,
            },
        )

        assert update_response.status_code == 403

        delete_response = await api_client.delete(
            f"/api/nurses/{nurse.id}"
        )

        assert delete_response.status_code == 403

        await db_session.refresh(nurse)
        assert nurse.is_active is True

    finally:
        restore_authenticated_user(previous_override)
# TEST 29: INACTIVE NURSE USER CANNOT BE UPDATED

@pytest.mark.asyncio
async def test_inactive_nurse_user_cannot_be_updated(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 236)

    admin = await create_user(db_session, 236, 2, hospital.id)

    nurse, nurse_user, department = await create_nurse(
        db_session, hospital, 236
    )

    nurse_user.is_active = False
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.put(
            f"/api/nurses/{nurse.id}",
            json={
                "department_id": department.id,
                "qualification": "M.Sc Nursing",
                "experience": 5,
                "is_active": True,
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == (
            "Cannot update a nurse whose user account is inactive"
        )

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_nurse_cannot_view_another_nurse_same_hospital(
    api_client,
    db_session,
):
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 901)

    nurse_one, user_one, department = await create_nurse(
        db_session, hospital, 901
    )

    nurse_two, user_two, department_two = await create_nurse(
        db_session, hospital, 902
    )

    previous_override = set_authenticated_user(user_one)

    try:
        response = await api_client.get(
            f"/api/nurses/{nurse_two.id}"
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_nurse_list_returns_only_own_profile(
    api_client,
    db_session,
):
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 903)

    nurse_one, user_one, department = await create_nurse(
        db_session, hospital, 903
    )

    nurse_two, user_two, department_two = await create_nurse(
        db_session, hospital, 904
    )

    previous_override = set_authenticated_user(user_one)

    try:
        response = await api_client.get("/api/nurses/")

        assert response.status_code == 200

        data = response.json()

        assert len(data) == 1
        assert data[0]["id"] == nurse_one.id
        assert data[0]["user_id"] == user_one.id

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_doctor_can_view_own_hospital_nurses(
    api_client,
    db_session,
):
    await create_role(db_session, 3, "Doctor")
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 905)

    nurse, nurse_user, department = await create_nurse(
        db_session, hospital, 905
    )

    doctor = await create_user(
        db_session,
        hospital_id=hospital.id,
        role_id=3,
    )

    previous_override = set_authenticated_user(doctor)

    try:
        response = await api_client.get("/api/nurses/")

        assert response.status_code == 200
        data = response.json()
        assert any(item["id"] == nurse.id for item in data)

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_doctor_can_view_own_hospital_nurses(
    api_client,
    db_session,
):
    await create_role(db_session, 3, "Doctor")
    await create_role(db_session, 4, "Nurse")

    hospital = await create_hospital(db_session, 906)

    nurse, nurse_user, department = await create_nurse(
        db_session, hospital, 906
    )

    doctor = await create_user(
        db_session, 907, 3, hospital.id
    )

    previous_override = set_authenticated_user(doctor)

    try:
        response = await api_client.get("/api/nurses/")

        assert response.status_code == 200

        data = response.json()

        assert any(item["id"] == nurse.id for item in data)

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_doctor_cannot_view_other_hospital_nurse(
    api_client,
    db_session,
):
    await create_role(db_session, 3, "Doctor")
    await create_role(db_session, 4, "Nurse")

    hospital_one = await create_hospital(db_session, 908)
    hospital_two = await create_hospital(db_session, 909)

    nurse, nurse_user, department = await create_nurse(
        db_session, hospital_two, 908
    )

    doctor = await create_user(
        db_session, 909, 3, hospital_one.id
    )

    previous_override = set_authenticated_user(doctor)

    try:
        response = await api_client.get(
            f"/api/nurses/{nurse.id}"
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_super_admin_can_view_nurses_across_hospitals(
    api_client,
    db_session,
):
    await create_role(db_session, 1, "Super Admin")
    await create_role(db_session, 4, "Nurse")

    hospital_one = await create_hospital(db_session, 910)
    hospital_two = await create_hospital(db_session, 911)

    nurse_one, user_one, department_one = await create_nurse(
        db_session, hospital_one, 910
    )

    nurse_two, user_two, department_two = await create_nurse(
        db_session, hospital_two, 911
    )

    admin = await create_user(
        db_session, 912, 1, None
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get("/api/nurses/")

        assert response.status_code == 200

        data = response.json()
        nurse_ids = {item["id"] for item in data}

        assert nurse_one.id in nurse_ids
        assert nurse_two.id in nurse_ids

    finally:
        restore_authenticated_user(previous_override)