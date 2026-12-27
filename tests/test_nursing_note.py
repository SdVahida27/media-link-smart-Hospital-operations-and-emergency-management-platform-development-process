import uuid
import pytest

from app.main import app
from app.core.auth import get_current_user

from app.models.user import User
from app.models.role import Role
from app.models.hospital import Hospital
from app.models.department import Department
from app.models.nurse import Nurse
from app.models.patient import Patient
from app.models.nursing_note import NursingNote


def set_authenticated_user(user):
    previous = app.dependency_overrides.get(get_current_user)

    async def override():
        return user

    app.dependency_overrides[get_current_user] = override
    return previous


def restore_authenticated_user(previous):
    if previous is None:
        app.dependency_overrides.pop(get_current_user, None)
    else:
        app.dependency_overrides[get_current_user] = previous


async def create_role(db_session, role_id, name):
    role = await db_session.get(Role, role_id)

    if role is None:
        role = Role(id=role_id, name=name)
        db_session.add(role)
        await db_session.flush()

    return role


async def create_hospital(db_session):
    uid = uuid.uuid4().hex[:8]

    hospital = Hospital(
        name=f"Nursing Hospital {uid}",
        email=f"nursing_{uid}@example.com",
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


async def create_user(db_session, role_id, hospital_id):
    uid = uuid.uuid4().hex[:10]

    user = User(
        username=f"nursing_user_{uid}",
        email=f"nursing_{uid}@example.com",
        password="test-password",
        role_id=role_id,
        hospital_id=hospital_id,
        is_active=True,
    )

    db_session.add(user)
    await db_session.flush()

    return user


async def create_nurse(db_session, hospital):
    await create_role(db_session, 4, "Nurse")

    department = Department(
        name=f"Nursing {uuid.uuid4().hex[:6]}",
        description="Nursing note test department",
        hospital_id=hospital.id,
        is_active=True,
    )

    db_session.add(department)
    await db_session.flush()

    nurse_user = await create_user(
        db_session,
        4,
        hospital.id,
    )

    nurse = Nurse(
        user_id=nurse_user.id,
        department_id=department.id,
        qualification="B.Sc Nursing",
        experience=3,
        is_active=True,
    )

    db_session.add(nurse)
    await db_session.flush()

    return nurse, nurse_user


async def create_patient(db_session, hospital):
    await create_role(db_session, 8, "Patient")

    patient_user = await create_user(
        db_session,
        8,
        hospital.id,
    )

    patient = Patient(
        user_id=patient_user.id,
        blood_group="O+",
        date_of_birth="2004-11-27",
        gender="Female",
        address="Test Patient Address",
        emergency_contact="9876543210",
        is_active=True,
    )

    db_session.add(patient)
    await db_session.flush()

    return patient, patient_user


def valid_note_payload(patient_id):
    return {
        "patient_id": patient_id,
        "note_type": "OBSERVATION",
        "note": "Patient is stable. Routine observation completed.",
    }


@pytest.mark.asyncio
async def test_nurse_can_create_nursing_note(api_client, db_session):
    hospital = await create_hospital(db_session)
    nurse, nurse_user = await create_nurse(db_session, hospital)
    patient, patient_user = await create_patient(db_session, hospital)

    previous = set_authenticated_user(nurse_user)

    try:
        response = await api_client.post(
            "/api/nursing-notes/",
            json=valid_note_payload(patient.id),
        )

        assert response.status_code == 201

        data = response.json()

        assert data["patient_id"] == patient.id
        assert data["nurse_id"] == nurse.id
        assert data["hospital_id"] == hospital.id
        assert data["note_type"] == "OBSERVATION"
        assert data["note"] == (
            "Patient is stable. Routine observation completed."
        )
        assert data["is_active"] is True

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_nurse_can_view_patient_nursing_notes(
    api_client,
    db_session,
):
    hospital = await create_hospital(db_session)
    nurse, nurse_user = await create_nurse(db_session, hospital)
    patient, patient_user = await create_patient(db_session, hospital)

    note = NursingNote(
        patient_id=patient.id,
        nurse_id=nurse.id,
        hospital_id=hospital.id,
        note_type="CARE",
        note="Medication assistance provided.",
    )

    db_session.add(note)
    await db_session.flush()

    previous = set_authenticated_user(nurse_user)

    try:
        response = await api_client.get(
            f"/api/nursing-notes/patient/{patient.id}"
        )

        assert response.status_code == 200

        data = response.json()

        assert len(data) == 1
        assert data[0]["patient_id"] == patient.id
        assert data[0]["note_type"] == "CARE"

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_nurse_cannot_create_note_for_other_hospital(
    api_client,
    db_session,
):
    hospital_one = await create_hospital(db_session)
    hospital_two = await create_hospital(db_session)

    nurse, nurse_user = await create_nurse(
        db_session,
        hospital_one,
    )

    patient, patient_user = await create_patient(
        db_session,
        hospital_two,
    )

    previous = set_authenticated_user(nurse_user)

    try:
        response = await api_client.post(
            "/api/nursing-notes/",
            json=valid_note_payload(patient.id),
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_non_nurse_cannot_create_nursing_note(
    api_client,
    db_session,
):
    hospital = await create_hospital(db_session)
    patient, patient_user = await create_patient(
        db_session,
        hospital,
    )

    previous = set_authenticated_user(patient_user)

    try:
        response = await api_client.post(
            "/api/nursing-notes/",
            json=valid_note_payload(patient.id),
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_inactive_nurse_cannot_create_nursing_note(
    api_client,
    db_session,
):
    hospital = await create_hospital(db_session)
    nurse, nurse_user = await create_nurse(
        db_session,
        hospital,
    )
    patient, patient_user = await create_patient(
        db_session,
        hospital,
    )

    nurse.is_active = False
    await db_session.flush()

    previous = set_authenticated_user(nurse_user)

    try:
        response = await api_client.post(
            "/api/nursing-notes/",
            json=valid_note_payload(patient.id),
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_nurse_cannot_create_note_for_inactive_patient(
    api_client,
    db_session,
):
    hospital = await create_hospital(db_session)
    nurse, nurse_user = await create_nurse(
        db_session,
        hospital,
    )
    patient, patient_user = await create_patient(
        db_session,
        hospital,
    )

    patient_user.is_active = False
    await db_session.flush()

    previous = set_authenticated_user(nurse_user)

    try:
        response = await api_client.post(
            "/api/nursing-notes/",
            json=valid_note_payload(patient.id),
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_nurse_cannot_create_empty_note(
    api_client,
    db_session,
):
    hospital = await create_hospital(db_session)
    nurse, nurse_user = await create_nurse(
        db_session,
        hospital,
    )
    patient, patient_user = await create_patient(
        db_session,
        hospital,
    )

    payload = valid_note_payload(patient.id)
    payload["note"] = "   "

    previous = set_authenticated_user(nurse_user)

    try:
        response = await api_client.post(
            "/api/nursing-notes/",
            json=payload,
        )

        assert response.status_code == 422

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_nurse_cannot_create_note_with_invalid_type(
    api_client,
    db_session,
):
    hospital = await create_hospital(db_session)
    nurse, nurse_user = await create_nurse(
        db_session,
        hospital,
    )
    patient, patient_user = await create_patient(
        db_session,
        hospital,
    )

    payload = valid_note_payload(patient.id)
    payload["note_type"] = "INVALID"

    previous = set_authenticated_user(nurse_user)

    try:
        response = await api_client.post(
            "/api/nursing-notes/",
            json=payload,
        )

        assert response.status_code == 422

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_nurse_cannot_view_other_hospital_patient_notes(
    api_client,
    db_session,
):
    hospital_one = await create_hospital(db_session)
    hospital_two = await create_hospital(db_session)

    nurse, nurse_user = await create_nurse(
        db_session,
        hospital_one,
    )

    patient, patient_user = await create_patient(
        db_session,
        hospital_two,
    )

    previous = set_authenticated_user(nurse_user)

    try:
        response = await api_client.get(
            f"/api/nursing-notes/patient/{patient.id}"
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_nurse_cannot_view_nonexistent_patient_notes(
    api_client,
    db_session,
):
    hospital = await create_hospital(db_session)
    nurse, nurse_user = await create_nurse(
        db_session,
        hospital,
    )

    previous = set_authenticated_user(nurse_user)

    try:
        response = await api_client.get(
            "/api/nursing-notes/patient/999999"
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous)