
import pytest

from app.main import app
from app.core.auth import get_current_user
from app.models.user import User
from app.models.role import Role
from app.models.hospital import Hospital
from app.models.department import Department
from app.models.doctor import Doctor
from datetime import date, time

from app.models.appointment import Appointment
from app.models.medical_record import MedicalRecord
from app.models.prescription import Prescription
from app.models.lab_report import LabReport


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
# DATABASE TEST HELPERS
# ============================================================

async def create_role(db_session, role_id, name):
    role = await db_session.get(Role, role_id)

    if role is None:
        role = Role(id=role_id, name=name)
        db_session.add(role)
        await db_session.flush()

    return role


async def create_hospital(db_session, suffix):
    hospital = Hospital(
        name=f"Test Hospital {suffix}",
        email=f"hospital{suffix}@example.com",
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
        username=f"testuser{suffix}",
        email=f"testuser{suffix}@example.com",
        password="test-password",
        role_id=role_id,
        hospital_id=hospital_id,
        is_active=True,
    )

    db_session.add(user)
    await db_session.flush()

    return user


async def create_doctor(db_session, hospital, suffix):
    await create_role(db_session, 3, "Doctor")

    department = Department(
        name=f"Cardiology {suffix}",
        hospital_id=hospital.id,
        is_active=True,
    )

    db_session.add(department)
    await db_session.flush()

    doctor_user = await create_user(
        db_session,
        suffix,
        3,
        hospital.id,
    )

    doctor = Doctor(
        user_id=doctor_user.id,
        department_id=department.id,
        specialization="Cardiology",
        qualification="MBBS, MD",
        experience=5,
        consultation_fee=500,
        is_active=True,
    )

    db_session.add(doctor)
    await db_session.flush()

    return doctor, doctor_user, department


# ============================================================
# TEST 1: DOCTOR CANNOT UPDATE OWN PROFILE
# ============================================================

@pytest.mark.asyncio
async def test_doctor_cannot_update_own_profile(api_client, db_session):
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 101)

    doctor, doctor_user, department = await create_doctor(
        db_session,
        hospital,
        101,
    )

    previous_override = set_authenticated_user(doctor_user)

    try:
        response = await api_client.put(
            f"/api/doctors/{doctor.id}",
            json={
                "department_id": department.id,
                "specialization": "Neurology",
                "qualification": "MBBS, MD",
                "experience": 6,
                "consultation_fee": 600,
            },
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 2: HOSPITAL ADMIN CANNOT UPDATE OTHER HOSPITAL DOCTOR
# ============================================================

@pytest.mark.asyncio
async def test_hospital_admin_cannot_update_other_hospital_doctor(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital_one = await create_hospital(db_session, 102)
    hospital_two = await create_hospital(db_session, 103)

    admin = await create_user(
        db_session,
        102,
        2,
        hospital_one.id,
    )

    doctor, doctor_user, department = await create_doctor(
        db_session,
        hospital_two,
        103,
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.put(
            f"/api/doctors/{doctor.id}",
            json={
                "department_id": department.id,
                "specialization": "Neurology",
                "qualification": "MBBS, MD",
                "experience": 6,
                "consultation_fee": 600,
            },
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 3: HOSPITAL ADMIN CAN UPDATE OWN HOSPITAL DOCTOR
# ============================================================

@pytest.mark.asyncio
async def test_hospital_admin_can_update_own_hospital_doctor(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 104)

    admin = await create_user(
        db_session,
        104,
        2,
        hospital.id,
    )

    doctor, doctor_user, department = await create_doctor(
        db_session,
        hospital,
        105,
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.put(
            f"/api/doctors/{doctor.id}",
            json={
                "department_id": department.id,
                "specialization": "Neurology",
                "qualification": "MBBS, MD",
                "experience": 6,
                "consultation_fee": 600,
            },
        )

        assert response.status_code == 200
        assert response.json()["specialization"] == "Neurology"
        assert response.json()["experience"] == 6
        assert response.json()["consultation_fee"] == 600

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 4: SUPER ADMIN CAN UPDATE ANY HOSPITAL DOCTOR
# ============================================================

@pytest.mark.asyncio
async def test_super_admin_can_update_any_hospital_doctor(
    api_client,
    db_session,
):
    await create_role(db_session, 1, "Super Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 106)

    super_admin = await create_user(
        db_session,
        106,
        1,
        None,
    )

    doctor, doctor_user, department = await create_doctor(
        db_session,
        hospital,
        107,
    )

    previous_override = set_authenticated_user(super_admin)

    try:
        response = await api_client.put(
            f"/api/doctors/{doctor.id}",
            json={
                "department_id": department.id,
                "specialization": "Neurology",
                "qualification": "MBBS, MD",
                "experience": 8,
                "consultation_fee": 700,
            },
        )

        assert response.status_code == 200
        assert response.json()["specialization"] == "Neurology"
        assert response.json()["experience"] == 8
        assert response.json()["consultation_fee"] == 700

    finally:
        restore_authenticated_user(previous_override)


# ============================================================
# TEST 5: HOSPITAL ADMIN CAN CREATE DOCTOR
# ============================================================

@pytest.mark.asyncio
async def test_hospital_admin_can_create_doctor(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 108)

    admin = await create_user(
        db_session,
        108,
        2,
        hospital.id,
    )

    doctor_user = await create_user(
        db_session,
        109,
        3,
        hospital.id,
    )

    department = Department(
        name="General Medicine 108",
        hospital_id=hospital.id,
        is_active=True,
    )

    db_session.add(department)
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/doctors/",
            json={
                "user_id": doctor_user.id,
                "department_id": department.id,
                "specialization": "General Medicine",
                "qualification": "MBBS, MD",
                "experience": 5,
                "consultation_fee": 500,
            },
        )

        assert response.status_code == 200
        assert response.json()["user_id"] == doctor_user.id
        assert response.json()["specialization"] == "General Medicine"

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_create_doctor_from_other_hospital(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital_one = await create_hospital(db_session, 110)
    hospital_two = await create_hospital(db_session, 111)

    admin = await create_user(
        db_session,
        110,
        2,
        hospital_one.id,
    )

    doctor_user = await create_user(
        db_session,
        111,
        3,
        hospital_two.id,
    )

    department = Department(
        name="General Medicine 110",
        hospital_id=hospital_one.id,
        is_active=True,
    )

    db_session.add(department)
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/doctors/",
            json={
                "user_id": doctor_user.id,
                "department_id": department.id,
                "specialization": "General Medicine",
                "qualification": "MBBS",
                "experience": 3,
                "consultation_fee": 400,
            },
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_create_doctor_for_inactive_user(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 112)

    admin = await create_user(
        db_session,
        112,
        2,
        hospital.id,
    )

    doctor_user = await create_user(
        db_session,
        113,
        3,
        hospital.id,
    )
    doctor_user.is_active = False

    department = Department(
        name="General Medicine 112",
        hospital_id=hospital.id,
        is_active=True,
    )

    db_session.add(department)
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/doctors/",
            json={
                "user_id": doctor_user.id,
                "department_id": department.id,
                "specialization": "General Medicine",
                "qualification": "MBBS",
                "experience": 3,
                "consultation_fee": 400,
            },
        )

        assert response.status_code == 400

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_create_doctor_for_non_doctor_user(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")
    await create_role(db_session, 8, "Patient")

    hospital = await create_hospital(db_session, 114)

    admin = await create_user(
        db_session,
        114,
        2,
        hospital.id,
    )

    patient_user = await create_user(
        db_session,
        115,
        8,
        hospital.id,
    )

    department = Department(
        name="General Medicine 114",
        hospital_id=hospital.id,
        is_active=True,
    )

    db_session.add(department)
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/doctors/",
            json={
                "user_id": patient_user.id,
                "department_id": department.id,
                "specialization": "General Medicine",
                "qualification": "MBBS",
                "experience": 3,
                "consultation_fee": 400,
            },
        )

        assert response.status_code == 400

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_create_doctor_with_other_hospital_department(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital_one = await create_hospital(db_session, 116)
    hospital_two = await create_hospital(db_session, 117)

    admin = await create_user(
        db_session,
        116,
        2,
        hospital_one.id,
    )

    doctor_user = await create_user(
        db_session,
        117,
        3,
        hospital_one.id,
    )

    department = Department(
        name="Cardiology 117",
        hospital_id=hospital_two.id,
        is_active=True,
    )

    db_session.add(department)
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/doctors/",
            json={
                "user_id": doctor_user.id,
                "department_id": department.id,
                "specialization": "Cardiology",
                "qualification": "MBBS, MD",
                "experience": 5,
                "consultation_fee": 500,
            },
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_create_doctor_with_inactive_department(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 118)

    admin = await create_user(
        db_session,
        118,
        2,
        hospital.id,
    )

    doctor_user = await create_user(
        db_session,
        119,
        3,
        hospital.id,
    )

    department = Department(
        name="Inactive Department 118",
        hospital_id=hospital.id,
        is_active=False,
    )

    db_session.add(department)
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/doctors/",
            json={
                "user_id": doctor_user.id,
                "department_id": department.id,
                "specialization": "General Medicine",
                "qualification": "MBBS",
                "experience": 3,
                "consultation_fee": 400,
            },
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_create_duplicate_doctor_profile(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 120)

    admin = await create_user(
        db_session,
        120,
        2,
        hospital.id,
    )

    doctor, doctor_user, department = await create_doctor(
        db_session,
        hospital,
        121,
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/doctors/",
            json={
                "user_id": doctor_user.id,
                "department_id": department.id,
                "specialization": "Cardiology",
                "qualification": "MBBS, MD",
                "experience": 5,
                "consultation_fee": 500,
            },
        )

        assert response.status_code == 400

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_create_doctor_with_invalid_user_id(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    hospital = await create_hospital(db_session, 122)

    admin = await create_user(
        db_session,
        122,
        2,
        hospital.id,
    )

    department = Department(
        name="Neurology 122",
        hospital_id=hospital.id,
        is_active=True,
    )
    db_session.add(department)
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/doctors/",
            json={
                "user_id": 999999,
                "department_id": department.id,
                "specialization": "Neurology",
                "qualification": "MBBS, MD",
                "experience": 5,
                "consultation_fee": 500,
            },
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_create_doctor_with_invalid_department_id(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 123)
    admin = await create_user(db_session, 123, 2, hospital.id)
    doctor_user = await create_user(db_session, 124, 3, hospital.id)

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/doctors/",
            json={
                "user_id": doctor_user.id,
                "department_id": 999999,
                "specialization": "Cardiology",
                "qualification": "MBBS, MD",
                "experience": 5,
                "consultation_fee": 500,
            },
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_create_doctor_with_negative_experience(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 125)
    admin = await create_user(db_session, 125, 2, hospital.id)
    doctor_user = await create_user(db_session, 126, 3, hospital.id)

    department = Department(
        name="Cardiology 125",
        hospital_id=hospital.id,
        is_active=True,
    )
    db_session.add(department)
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/doctors/",
            json={
                "user_id": doctor_user.id,
                "department_id": department.id,
                "specialization": "Cardiology",
                "qualification": "MBBS, MD",
                "experience": -1,
                "consultation_fee": 500,
            },
        )

        assert response.status_code == 422

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_create_doctor_with_negative_consultation_fee(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 127)
    admin = await create_user(db_session, 127, 2, hospital.id)
    doctor_user = await create_user(db_session, 128, 3, hospital.id)

    department = Department(
        name="Cardiology 127",
        hospital_id=hospital.id,
        is_active=True,
    )
    db_session.add(department)
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/doctors/",
            json={
                "user_id": doctor_user.id,
                "department_id": department.id,
                "specialization": "Cardiology",
                "qualification": "MBBS, MD",
                "experience": 5,
                "consultation_fee": -100,
            },
        )

        assert response.status_code == 422

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_create_doctor_with_blank_specialization(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 129)
    admin = await create_user(db_session, 129, 2, hospital.id)
    doctor_user = await create_user(db_session, 130, 3, hospital.id)

    department = Department(
        name="Cardiology 129",
        hospital_id=hospital.id,
        is_active=True,
    )
    db_session.add(department)
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/doctors/",
            json={
                "user_id": doctor_user.id,
                "department_id": department.id,
                "specialization": "   ",
                "qualification": "MBBS, MD",
                "experience": 5,
                "consultation_fee": 500,
            },
        )

        assert response.status_code == 422

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_create_doctor_with_blank_qualification(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 131)
    admin = await create_user(db_session, 131, 2, hospital.id)
    doctor_user = await create_user(db_session, 132, 3, hospital.id)

    department = Department(
        name="Cardiology 131",
        hospital_id=hospital.id,
        is_active=True,
    )
    db_session.add(department)
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.post(
            "/api/doctors/",
            json={
                "user_id": doctor_user.id,
                "department_id": department.id,
                "specialization": "Cardiology",
                "qualification": "   ",
                "experience": 5,
                "consultation_fee": 500,
            },
        )

        assert response.status_code == 422

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_can_view_only_own_hospital_doctors(
    api_client,
    db_session,
):
    await create_role(db_session, 1, "Super Admin")
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital1 = await create_hospital(db_session, 133)
    hospital2 = await create_hospital(db_session, 134)

    admin = await create_user(db_session, 133, 2, hospital1.id)

    doctor1, user1, _ = await create_doctor(db_session, hospital1, 134)
    doctor2, user2, _ = await create_doctor(db_session, hospital2, 135)

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get("/api/doctors/")

        assert response.status_code == 200

        returned_user_ids = {
            doctor["user_id"] for doctor in response.json()
        }

        assert user1.id in returned_user_ids
        assert user2.id not in returned_user_ids

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_super_admin_can_view_doctors_from_all_hospitals(
    api_client,
    db_session,
):
    await create_role(db_session, 1, "Super Admin")
    await create_role(db_session, 3, "Doctor")

    hospital1 = await create_hospital(db_session, 136)
    hospital2 = await create_hospital(db_session, 137)

    super_admin = await create_user(db_session, 136, 1, None)

    _, user1, _ = await create_doctor(db_session, hospital1, 137)
    _, user2, _ = await create_doctor(db_session, hospital2, 138)

    previous_override = set_authenticated_user(super_admin)

    try:
        response = await api_client.get("/api/doctors/")

        assert response.status_code == 200

        returned_user_ids = {
            doctor["user_id"] for doctor in response.json()
        }

        assert user1.id in returned_user_ids
        assert user2.id in returned_user_ids

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_patient_can_view_own_hospital_doctors(
    api_client,
    db_session,
):
    await create_role(db_session, 8, "Patient")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 139)

    patient = await create_user(db_session, 139, 8, hospital.id)
    _, doctor_user, _ = await create_doctor(db_session, hospital, 140)

    previous_override = set_authenticated_user(patient)

    try:
        response = await api_client.get("/api/doctors/")

        assert response.status_code == 200

        returned_user_ids = {
            doctor["user_id"] for doctor in response.json()
        }

        assert doctor_user.id in returned_user_ids

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_can_view_own_hospital_doctor(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 142)
    admin = await create_user(db_session, 142, 2, hospital.id)

    doctor, doctor_user, _ = await create_doctor(
        db_session, hospital, 143
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get(f"/api/doctors/{doctor.id}")

        assert response.status_code == 200
        assert response.json()["user_id"] == doctor_user.id

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_view_other_hospital_doctor(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital1 = await create_hospital(db_session, 144)
    hospital2 = await create_hospital(db_session, 145)

    admin = await create_user(db_session, 144, 2, hospital1.id)

    doctor, _, _ = await create_doctor(
        db_session, hospital2, 146
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get(f"/api/doctors/{doctor.id}")

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_super_admin_can_view_doctor_from_any_hospital(
    api_client,
    db_session,
):
    await create_role(db_session, 1, "Super Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 147)
    super_admin = await create_user(db_session, 147, 1, None)

    doctor, doctor_user, _ = await create_doctor(
        db_session, hospital, 148
    )

    previous_override = set_authenticated_user(super_admin)

    try:
        response = await api_client.get(f"/api/doctors/{doctor.id}")

        assert response.status_code == 200
        assert response.json()["user_id"] == doctor_user.id

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_doctor_can_view_another_doctor_in_same_hospital(
    api_client,
    db_session,
):
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 149)

    current_doctor, _, _ = await create_doctor(
        db_session, hospital, 149
    )
    target_doctor, target_user, _ = await create_doctor(
        db_session, hospital, 150
    )

    previous_override = set_authenticated_user(
        await db_session.get(User, current_doctor.user_id)
    )

    try:
        response = await api_client.get(
            f"/api/doctors/{target_doctor.id}"
        )

        assert response.status_code == 200
        assert response.json()["user_id"] == target_user.id

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_view_inactive_doctor(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 151)
    admin = await create_user(db_session, 151, 2, hospital.id)

    doctor, _, _ = await create_doctor(
        db_session, hospital, 152
    )
    doctor.is_active = False
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get(
            f"/api/doctors/{doctor.id}"
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_pharmacist_cannot_view_doctor_details(
    api_client,
    db_session,
):
    await create_role(db_session, 7, "Pharmacist")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 153)
    pharmacist = await create_user(db_session, 153, 7, hospital.id)

    doctor, _, _ = await create_doctor(
        db_session, hospital, 154
    )

    previous_override = set_authenticated_user(pharmacist)

    try:
        response = await api_client.get(
            f"/api/doctors/{doctor.id}"
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_can_deactivate_own_hospital_doctor(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 155)
    admin = await create_user(db_session, 155, 2, hospital.id)

    doctor, _, _ = await create_doctor(
        db_session, hospital, 156
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.delete(
            f"/api/doctors/{doctor.id}"
        )

        assert response.status_code == 200

        await db_session.refresh(doctor)
        assert doctor.is_active is False

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_super_admin_can_deactivate_doctor_from_any_hospital(
    api_client,
    db_session,
):
    await create_role(db_session, 1, "Super Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 157)
    super_admin = await create_user(db_session, 157, 1, None)

    doctor, _, _ = await create_doctor(
        db_session, hospital, 158
    )

    previous_override = set_authenticated_user(super_admin)

    try:
        response = await api_client.delete(
            f"/api/doctors/{doctor.id}"
        )

        assert response.status_code == 200

        await db_session.refresh(doctor)
        assert doctor.is_active is False

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_deactivate_other_hospital_doctor(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital1 = await create_hospital(db_session, 159)
    hospital2 = await create_hospital(db_session, 160)

    admin = await create_user(db_session, 159, 2, hospital1.id)

    doctor, _, _ = await create_doctor(
        db_session, hospital2, 161
    )

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.delete(
            f"/api/doctors/{doctor.id}"
        )

        assert response.status_code == 403

        await db_session.refresh(doctor)
        assert doctor.is_active is True

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_doctor_cannot_deactivate_own_profile(
    api_client,
    db_session,
):
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 162)

    doctor, doctor_user, _ = await create_doctor(
        db_session, hospital, 162
    )

    previous_override = set_authenticated_user(doctor_user)

    try:
        response = await api_client.delete(
            f"/api/doctors/{doctor.id}"
        )

        assert response.status_code == 403

        await db_session.refresh(doctor)
        assert doctor.is_active is True

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_nurse_cannot_deactivate_doctor(
    api_client,
    db_session,
):
    await create_role(db_session, 4, "Nurse")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 163)
    nurse = await create_user(db_session, 163, 4, hospital.id)

    doctor, _, _ = await create_doctor(
        db_session, hospital, 164
    )

    previous_override = set_authenticated_user(nurse)

    try:
        response = await api_client.delete(
            f"/api/doctors/{doctor.id}"
        )

        assert response.status_code == 403

        await db_session.refresh(doctor)
        assert doctor.is_active is True

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_hospital_admin_cannot_deactivate_nonexistent_doctor(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")

    hospital = await create_hospital(db_session, 165)
    admin = await create_user(db_session, 165, 2, hospital.id)

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.delete(
            "/api/doctors/999999"
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous_override)


@pytest.mark.asyncio
async def test_hospital_admin_cannot_deactivate_already_inactive_doctor(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 166)
    admin = await create_user(db_session, 166, 2, hospital.id)

    doctor, _, _ = await create_doctor(
        db_session, hospital, 167
    )

    doctor.is_active = False
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.delete(
            f"/api/doctors/{doctor.id}"
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_nurse_can_view_own_hospital_doctors(
    api_client,
    db_session,
):
    await create_role(db_session, 4, "Nurse")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 168)
    nurse = await create_user(db_session, 168, 4, hospital.id)

    doctor, _, _ = await create_doctor(
        db_session, hospital, 169
    )

    previous_override = set_authenticated_user(nurse)

    try:
        response = await api_client.get("/api/doctors/")

        assert response.status_code == 200
        assert any(
            item["id"] == doctor.id
            for item in response.json()
        )

    finally:
        restore_authenticated_user(previous_override)


@pytest.mark.asyncio
async def test_hospital_admin_cannot_view_nonexistent_doctor(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")

    hospital = await create_hospital(db_session, 170)
    admin = await create_user(db_session, 170, 2, hospital.id)

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get("/api/doctors/999999")

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous_override)


@pytest.mark.asyncio
async def test_hospital_admin_cannot_view_doctor_with_inactive_user(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 171)
    admin = await create_user(db_session, 171, 2, hospital.id)

    doctor, doctor_user, _ = await create_doctor(
        db_session, hospital, 172
    )

    doctor_user.is_active = False
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get(
            f"/api/doctors/{doctor.id}"
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous_override)


@pytest.mark.asyncio
async def test_inactive_doctor_user_not_in_doctor_list(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 173)
    admin = await create_user(db_session, 173, 2, hospital.id)

    doctor, doctor_user, _ = await create_doctor(
        db_session, hospital, 174
    )

    doctor_user.is_active = False
    await db_session.flush()

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get("/api/doctors/")

        assert response.status_code == 200
        assert all(
            item["id"] != doctor.id
            for item in response.json()
        )

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_doctor_can_view_own_profile(
    api_client,
    db_session,
):
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 175)
    doctor, doctor_user, _ = await create_doctor(
        db_session, hospital, 176
    )

    previous_override = set_authenticated_user(doctor_user)

    try:
        response = await api_client.get(
            "/api/doctors/my-profile"
        )

        assert response.status_code == 200
        assert response.json()["doctor_id"] == doctor.id
        assert response.json()["user_id"] == doctor_user.id

    finally:
        restore_authenticated_user(previous_override)


@pytest.mark.asyncio
async def test_hospital_admin_cannot_view_doctor_my_profile(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")

    hospital = await create_hospital(db_session, 177)
    admin = await create_user(db_session, 177, 2, hospital.id)

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get(
            "/api/doctors/my-profile"
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous_override)


@pytest.mark.asyncio
async def test_doctor_without_profile_gets_404(
    api_client,
    db_session,
):
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 178)
    doctor_user = await create_user(
        db_session, 178, 3, hospital.id
    )

    previous_override = set_authenticated_user(doctor_user)

    try:
        response = await api_client.get(
            "/api/doctors/my-profile"
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_doctor_can_view_dashboard_with_zero_counts(
    api_client,
    db_session,
):
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 179)
    doctor, doctor_user, _ = await create_doctor(
        db_session, hospital, 180
    )

    previous_override = set_authenticated_user(doctor_user)

    try:
        response = await api_client.get(
            "/api/doctors/dashboard"
        )

        assert response.status_code == 200

        data = response.json()

        assert data["doctor_id"] == doctor.id
        assert data["user_id"] == doctor_user.id
        assert data["hospital_id"] == hospital.id
        assert data["today_appointments"] == 0
        assert data["pending_appointments"] == 0
        assert data["completed_appointments"] == 0
        assert data["total_patients"] == 0
        assert data["total_lab_reports"] == 0

    finally:
        restore_authenticated_user(previous_override)


@pytest.mark.asyncio
async def test_hospital_admin_cannot_view_doctor_dashboard(
    api_client,
    db_session,
):
    await create_role(db_session, 2, "Hospital Admin")

    hospital = await create_hospital(db_session, 181)
    admin = await create_user(db_session, 181, 2, hospital.id)

    previous_override = set_authenticated_user(admin)

    try:
        response = await api_client.get(
            "/api/doctors/dashboard"
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous_override)


@pytest.mark.asyncio
async def test_doctor_without_profile_cannot_view_dashboard(
    api_client,
    db_session,
):
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 182)
    doctor_user = await create_user(
        db_session, 182, 3, hospital.id
    )

    previous_override = set_authenticated_user(doctor_user)

    try:
        response = await api_client.get(
            "/api/doctors/dashboard"
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous_override)


@pytest.mark.asyncio
async def test_inactive_doctor_profile_cannot_view_dashboard(
    api_client,
    db_session,
):
    await create_role(db_session, 3, "Doctor")

    hospital = await create_hospital(db_session, 183)
    doctor, doctor_user, _ = await create_doctor(
        db_session, hospital, 184
    )

    doctor.is_active = False
    await db_session.flush()

    previous_override = set_authenticated_user(doctor_user)

    try:
        response = await api_client.get(
            "/api/doctors/dashboard"
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous_override)
@pytest.mark.asyncio
async def test_doctor_dashboard_appointment_counts_are_accurate(
    api_client,
    db_session,
):
    await create_role(db_session, 3, "Doctor")
    await create_role(db_session, 8, "Patient")

    hospital = await create_hospital(db_session, 185)
    other_hospital = await create_hospital(db_session, 186)

    doctor, doctor_user, _ = await create_doctor(
        db_session, hospital, 187
    )

    patient1 = await create_user(
        db_session, 188, 8, hospital.id
    )
    patient2 = await create_user(
        db_session, 189, 8, hospital.id
    )
    other_patient = await create_user(
        db_session, 190, 8, other_hospital.id
    )

    today = date.today()

    appointments = [
        Appointment(
            patient_id=patient1.id,
            doctor_id=doctor.id,
            appointment_date=today,
            appointment_time=time(9, 0),
            reason="Fever",
            status="Pending",
            is_active=True,
        ),
        Appointment(
            patient_id=patient1.id,
            doctor_id=doctor.id,
            appointment_date=today,
            appointment_time=time(10, 0),
            reason="Headache",
            status="Completed",
            is_active=True,
        ),
        Appointment(
            patient_id=patient2.id,
            doctor_id=doctor.id,
            appointment_date=today,
            appointment_time=time(11, 0),
            reason="Checkup",
            status="Pending",
            is_active=True,
        ),
        Appointment(
            patient_id=other_patient.id,
            doctor_id=doctor.id,
            appointment_date=today,
            appointment_time=time(12, 0),
            reason="Other hospital",
            status="Pending",
            is_active=True,
        ),
    ]

    db_session.add_all(appointments)
    await db_session.flush()

    previous_override = set_authenticated_user(doctor_user)

    try:
        response = await api_client.get(
            "/api/doctors/dashboard"
        )

        assert response.status_code == 200

        data = response.json()

        assert data["today_appointments"] == 3
        assert data["pending_appointments"] == 2
        assert data["completed_appointments"] == 1
        assert data["total_patients"] == 2

    finally:
        restore_authenticated_user(previous_override)

@pytest.mark.asyncio
async def test_doctor_today_appointments_filters_and_sorts_correctly(
    api_client, db_session
):
    hospital = await create_hospital(db_session, 191)
    doctor, doctor_user, _ = await create_doctor(
        db_session, hospital, 191
    )

    other_doctor, _, _ = await create_doctor(
        db_session, hospital, 192
    )

    await create_role(db_session, 8, "Patient")

    patient1 = await create_user(
        db_session, 193, 8, hospital.id
    )
    patient2 = await create_user(
        db_session, 194, 8, hospital.id
    )

    inactive_patient = await create_user(
        db_session, 195, 8, hospital.id
    )
    inactive_patient.is_active = False

    other_hospital = await create_hospital(db_session, 192)
    other_hospital_patient = await create_user(
        db_session, 196, 8, other_hospital.id
    )

    today = date.today()

    late_appointment = Appointment(
        patient_id=patient1.id,
        doctor_id=doctor.id,
        appointment_date=today,
        appointment_time=time(11, 0),
        reason="Late appointment",
        status="Pending",
        is_active=True,
    )

    early_appointment = Appointment(
        patient_id=patient2.id,
        doctor_id=doctor.id,
        appointment_date=today,
        appointment_time=time(9, 0),
        reason="Early appointment",
        status="Pending",
        is_active=True,
    )

    yesterday_appointment = Appointment(
        patient_id=patient1.id,
        doctor_id=doctor.id,
        appointment_date=date.fromordinal(today.toordinal() - 1),
        appointment_time=time(10, 0),
        reason="Yesterday appointment",
        status="Pending",
        is_active=True,
    )

    other_doctor_appointment = Appointment(
        patient_id=patient1.id,
        doctor_id=other_doctor.id,
        appointment_date=today,
        appointment_time=time(8, 0),
        reason="Other doctor appointment",
        status="Pending",
        is_active=True,
    )

    inactive_appointment = Appointment(
        patient_id=patient1.id,
        doctor_id=doctor.id,
        appointment_date=today,
        appointment_time=time(12, 0),
        reason="Inactive appointment",
        status="Pending",
        is_active=False,
    )

    inactive_patient_appointment = Appointment(
        patient_id=inactive_patient.id,
        doctor_id=doctor.id,
        appointment_date=today,
        appointment_time=time(13, 0),
        reason="Inactive patient appointment",
        status="Pending",
        is_active=True,
    )

    other_hospital_appointment = Appointment(
        patient_id=other_hospital_patient.id,
        doctor_id=doctor.id,
        appointment_date=today,
        appointment_time=time(14, 0),
        reason="Other hospital patient",
        status="Pending",
        is_active=True,
    )

    db_session.add_all([
        late_appointment,
        early_appointment,
        yesterday_appointment,
        other_doctor_appointment,
        inactive_appointment,
        inactive_patient_appointment,
        other_hospital_appointment,
    ])
    await db_session.flush()

    previous_override = set_authenticated_user(doctor_user)

    try:
        response = await api_client.get(
            "/api/doctors/today-appointments"
        )
    finally:
        restore_authenticated_user(previous_override)

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2
    assert [item["appointment_id"] for item in data] == [
        early_appointment.id,
        late_appointment.id,
    ]


@pytest.mark.asyncio
async def test_doctor_today_appointments_returns_empty_list(
    api_client, db_session
):
    hospital = await create_hospital(db_session, 197)
    doctor, doctor_user, _ = await create_doctor(
        db_session, hospital, 197
    )

    previous_override = set_authenticated_user(doctor_user)

    try:
        response = await api_client.get(
            "/api/doctors/today-appointments"
        )
    finally:
        restore_authenticated_user(previous_override)

    assert response.status_code == 200
    assert response.json() == []

@pytest.mark.asyncio
async def test_doctor_can_view_patient_complete_history(
    api_client, db_session
):
    hospital = await create_hospital(db_session, 198)
    doctor, doctor_user, _ = await create_doctor(
        db_session, hospital, 198
    )
    other_doctor, _, _ = await create_doctor(
        db_session, hospital, 199
    )

    await create_role(db_session, 8, "Patient")
    patient = await create_user(db_session, 200, 8, hospital.id)

    own_appointment = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        appointment_date=date.today(),
        appointment_time=time(10, 0),
        reason="Fever",
        status="Completed",
        is_active=True,
    )

    other_appointment = Appointment(
        patient_id=patient.id,
        doctor_id=other_doctor.id,
        appointment_date=date.today(),
        appointment_time=time(11, 0),
        reason="Other doctor consultation",
        status="Completed",
        is_active=True,
    )

    db_session.add_all([own_appointment, other_appointment])
    await db_session.flush()

    own_record = MedicalRecord(
        appointment_id=own_appointment.id,
        patient_id=patient.id,
        doctor_id=doctor.id,
        symptoms="Fever",
        diagnosis="Viral fever",
        treatment="Rest and fluids",
        notes="Follow up if needed",
        is_active=True,
    )

    other_record = MedicalRecord(
        appointment_id=other_appointment.id,
        patient_id=patient.id,
        doctor_id=other_doctor.id,
        symptoms="Headache",
        diagnosis="Migraine",
        treatment="Medication",
        notes="Other doctor record",
        is_active=True,
    )

    db_session.add_all([own_record, other_record])
    await db_session.flush()

    own_prescription = Prescription(
        medical_record_id=own_record.id,
        medicine_name="Paracetamol",
        dosage="500mg",
        frequency="Twice daily",
        duration="3 days",
        instructions="After food",
        is_active=True,
    )

    other_prescription = Prescription(
        medical_record_id=other_record.id,
        medicine_name="Other Medicine",
        dosage="100mg",
        frequency="Once daily",
        duration="2 days",
        is_active=True,
    )

    db_session.add_all([own_prescription, other_prescription])

    own_lab_report = LabReport(
        medical_record_id=own_record.id,
        patient_id=patient.id,
        doctor_id=doctor.id,
        test_name="Blood Test",
        test_result="Normal",
        remarks="Normal report",
        report_date=date.today(),
        is_active=True,
    )

    other_lab_report = LabReport(
        medical_record_id=other_record.id,
        patient_id=patient.id,
        doctor_id=other_doctor.id,
        test_name="Other Test",
        test_result="Other result",
        remarks="Other doctor report",
        report_date=date.today(),
        is_active=True,
    )

    db_session.add_all([own_lab_report, other_lab_report])
    await db_session.flush()

    previous_override = set_authenticated_user(doctor_user)

    try:
        response = await api_client.get(
            f"/api/doctors/patients/{patient.id}/history"
        )
    finally:
        restore_authenticated_user(previous_override)

    assert response.status_code == 200

    data = response.json()

    assert data["patient"]["patient_id"] == patient.id
    assert len(data["appointments"]) == 1
    assert data["appointments"][0]["appointment_id"] == own_appointment.id

    assert len(data["medical_records"]) == 1
    assert data["medical_records"][0]["medical_record_id"] == own_record.id

    assert len(data["prescriptions"]) == 1
    assert data["prescriptions"][0]["prescription_id"] == own_prescription.id

    assert len(data["lab_reports"]) == 1
    assert data["lab_reports"][0]["lab_report_id"] == own_lab_report.id


@pytest.mark.asyncio
async def test_doctor_history_excludes_inactive_records(
    api_client, db_session
):
    hospital = await create_hospital(db_session, 201)
    doctor, doctor_user, _ = await create_doctor(
        db_session, hospital, 201
    )

    await create_role(db_session, 8, "Patient")
    patient = await create_user(db_session, 202, 8, hospital.id)

    appointment = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        appointment_date=date.today(),
        appointment_time=time(10, 0),
        reason="Checkup",
        status="Completed",
        is_active=False,
    )

    db_session.add(appointment)
    await db_session.flush()

    inactive_record = MedicalRecord(
        appointment_id=appointment.id,
        patient_id=patient.id,
        doctor_id=doctor.id,
        symptoms="Old symptoms",
        diagnosis="Old diagnosis",
        treatment="Old treatment",
        is_active=False,
    )

    db_session.add(inactive_record)
    await db_session.flush()

    previous_override = set_authenticated_user(doctor_user)

    try:
        response = await api_client.get(
            f"/api/doctors/patients/{patient.id}/history"
        )
    finally:
        restore_authenticated_user(previous_override)

    assert response.status_code == 200

    data = response.json()

    assert data["appointments"] == []
    assert data["medical_records"] == []
    assert data["prescriptions"] == []
    assert data["lab_reports"] == []


@pytest.mark.asyncio
async def test_doctor_cannot_view_other_hospital_patient_history(
    api_client, db_session
):
    hospital = await create_hospital(db_session, 203)
    doctor, doctor_user, _ = await create_doctor(
        db_session, hospital, 203
    )

    other_hospital = await create_hospital(db_session, 204)
    await create_role(db_session, 8, "Patient")

    patient = await create_user(
        db_session, 205, 8, other_hospital.id
    )

    previous_override = set_authenticated_user(doctor_user)

    try:
        response = await api_client.get(
            f"/api/doctors/patients/{patient.id}/history"
        )
    finally:
        restore_authenticated_user(previous_override)

    assert response.status_code == 404
    assert response.json()["detail"] == "Patient not found"


@pytest.mark.asyncio
async def test_doctor_cannot_view_inactive_or_nonexistent_patient_history(
    api_client, db_session
):
    hospital = await create_hospital(db_session, 206)
    doctor, doctor_user, _ = await create_doctor(
        db_session, hospital, 206
    )

    await create_role(db_session, 8, "Patient")

    inactive_patient = await create_user(
        db_session, 207, 8, hospital.id
    )
    inactive_patient.is_active = False

    await db_session.flush()

    previous_override = set_authenticated_user(doctor_user)

    try:
        inactive_response = await api_client.get(
            f"/api/doctors/patients/{inactive_patient.id}/history"
        )

        missing_response = await api_client.get(
            "/api/doctors/patients/999999/history"
        )
    finally:
        restore_authenticated_user(previous_override)

    assert inactive_response.status_code == 404
    assert inactive_response.json()["detail"] == "Patient not found"

    assert missing_response.status_code == 404
    assert missing_response.json()["detail"] == "Patient not found"



