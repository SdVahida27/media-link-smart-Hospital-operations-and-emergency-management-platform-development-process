import uuid
from datetime import date, time

import pytest

from app.main import app
from app.core.auth import get_current_user

from app.models.user import User
from app.models.role import Role
from app.models.hospital import Hospital
from app.models.department import Department
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.models.appointment import Appointment
from app.models.medical_record import MedicalRecord
from app.models.room import Room
from app.models.bed import Bed
from app.models.admission import Admission
from app.models.discharge_summary import DischargeSummary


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
        name=f"Discharge Hospital {uid}",
        email=f"discharge_{uid}@example.com",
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
        username=f"discharge_{uid}",
        email=f"discharge_{uid}@example.com",
        password="test-password",
        role_id=role_id,
        hospital_id=hospital_id,
        is_active=True,
    )

    db_session.add(user)
    await db_session.flush()

    return user


async def create_test_context(db_session):
    await create_role(db_session, 3, "Doctor")
    await create_role(db_session, 4, "Nurse")
    await create_role(db_session, 5, "Receptionist")
    await create_role(db_session, 8, "Patient")

    hospital = await create_hospital(db_session)

    department = Department(
        name=f"Discharge Department {uuid.uuid4().hex[:6]}",
        description="Discharge summary test department",
        hospital_id=hospital.id,
        is_active=True,
    )

    db_session.add(department)
    await db_session.flush()

    doctor_user = await create_user(
        db_session, 3, hospital.id
    )

    doctor = Doctor(
        user_id=doctor_user.id,
        department_id=department.id,
        specialization="General Medicine",
        qualification="MBBS",
        experience=5,
        consultation_fee=500,
        is_active=True,
    )

    db_session.add(doctor)
    await db_session.flush()

    patient_user = await create_user(
        db_session, 8, hospital.id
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

    appointment = Appointment(
        patient_id=patient_user.id,
        doctor_id=doctor.id,
        appointment_date=date.today(),
        appointment_time=time(9, 0),
        reason="General checkup",
        status="Completed",
        is_active=True,
    )

    db_session.add(appointment)
    await db_session.flush()

    medical_record = MedicalRecord(
        appointment_id=appointment.id,
        patient_id=patient_user.id,
        doctor_id=doctor.id,
        symptoms="Fever",
        diagnosis="Viral fever",
        treatment="Medication and rest",
        notes="Patient improved",
        is_active=True,
    )

    db_session.add(medical_record)

    room = Room(
        hospital_id=hospital.id,
        room_number=f"R-{uuid.uuid4().hex[:6]}",
        room_type="GENERAL",
        floor_number=1,
        is_active=True,
    )

    db_session.add(room)
    await db_session.flush()

    bed = Bed(
        room_id=room.id,
        bed_number=f"B-{uuid.uuid4().hex[:6]}",
        bed_type="GENERAL",
        status="OCCUPIED",
        is_active=True,
    )

    db_session.add(bed)
    await db_session.flush()

    admission = Admission(
        patient_id=patient_user.id,
        bed_id=bed.id,
        admission_date=date.today(),
        reason="Viral fever treatment",
        status="ADMITTED",
        is_active=True,
    )

    db_session.add(admission)
    await db_session.flush()

    nurse_user = await create_user(
        db_session, 4, hospital.id
    )

    receptionist_user = await create_user(
        db_session, 5, hospital.id
    )

    return {
        "hospital": hospital,
        "doctor": doctor,
        "doctor_user": doctor_user,
        "patient": patient,
        "patient_user": patient_user,
        "admission": admission,
        "bed": bed,
        "nurse_user": nurse_user,
        "receptionist_user": receptionist_user,
    }


def valid_summary_payload(admission_id):
    return {
        "admission_id": admission_id,
        "final_diagnosis": "Viral fever",
        "treatment_summary": "Patient received medication and supportive treatment.",
        "discharge_medications": "Paracetamol as prescribed",
        "condition_at_discharge": "STABLE",
        "follow_up_instructions": "Follow up with doctor after seven days.",
    }


async def create_existing_summary(db_session, context):
    summary = DischargeSummary(
        admission_id=context["admission"].id,
        patient_id=context["patient_user"].id,
        doctor_id=context["doctor"].id,
        hospital_id=context["hospital"].id,
        final_diagnosis="Viral fever",
        treatment_summary="Treatment completed.",
        discharge_medications="Paracetamol",
        condition_at_discharge="STABLE",
        follow_up_instructions="Follow up after seven days.",
        is_active=True,
    )

    db_session.add(summary)
    await db_session.flush()

    return summary


@pytest.mark.asyncio
async def test_doctor_can_create_discharge_summary(
    api_client, db_session
):
    context = await create_test_context(db_session)

    previous = set_authenticated_user(context["doctor_user"])

    try:
        response = await api_client.post(
            "/api/discharge-summaries/",
            json=valid_summary_payload(context["admission"].id),
        )

        assert response.status_code == 201

        data = response.json()

        assert data["admission_id"] == context["admission"].id
        assert data["patient_id"] == context["patient_user"].id
        assert data["doctor_id"] == context["doctor"].id
        assert data["hospital_id"] == context["hospital"].id
        assert data["discharge_date"] is None
        assert data["is_active"] is True

        # Creating summary must not discharge admission.
        assert context["admission"].status == "ADMITTED"
        assert context["admission"].is_active is True

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_doctor_cannot_create_duplicate_summary(
    api_client, db_session
):
    context = await create_test_context(db_session)

    await create_existing_summary(db_session, context)

    previous = set_authenticated_user(context["doctor_user"])

    try:
        response = await api_client.post(
            "/api/discharge-summaries/",
            json=valid_summary_payload(context["admission"].id),
        )

        assert response.status_code == 409

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_patient_can_view_own_discharge_summary(
    api_client, db_session
):
    context = await create_test_context(db_session)

    summary = await create_existing_summary(
        db_session, context
    )

    previous = set_authenticated_user(context["patient_user"])

    try:
        response = await api_client.get(
            f"/api/discharge-summaries/{summary.id}"
        )

        assert response.status_code == 200
        assert response.json()["patient_id"] == context["patient_user"].id

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_receptionist_cannot_view_discharge_summaries(
    api_client, db_session
):
    context = await create_test_context(db_session)

    await create_existing_summary(db_session, context)

    previous = set_authenticated_user(
        context["receptionist_user"]
    )

    try:
        response = await api_client.get(
            "/api/discharge-summaries/"
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_cannot_discharge_without_summary(
    api_client, db_session
):
    context = await create_test_context(db_session)

    previous = set_authenticated_user(context["nurse_user"])

    try:
        response = await api_client.patch(
            f"/api/admissions/{context['admission'].id}/discharge"
        )

        assert response.status_code == 400

        assert context["admission"].status == "ADMITTED"
        assert context["admission"].is_active is True
        assert context["bed"].status == "OCCUPIED"

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_discharge_updates_summary_and_releases_bed(
    api_client, db_session
):
    context = await create_test_context(db_session)

    summary = await create_existing_summary(
        db_session, context
    )

    previous = set_authenticated_user(context["nurse_user"])

    try:
        response = await api_client.patch(
            f"/api/admissions/{context['admission'].id}/discharge"
        )

        assert response.status_code == 200

        await db_session.refresh(context["admission"])
        await db_session.refresh(context["bed"])
        await db_session.refresh(summary)

        assert context["admission"].status == "DISCHARGED"
        assert context["admission"].is_active is False

        assert context["admission"].discharge_date is not None
        assert summary.discharge_date == context["admission"].discharge_date

        assert context["bed"].status == "AVAILABLE"

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_patient_cannot_view_another_patients_discharge_summary(
    api_client, db_session
):
    context = await create_test_context(db_session)

    summary = await create_existing_summary(db_session, context)

    another_patient = await create_user(
        db_session, 8, context["hospital"].id
    )

    previous = set_authenticated_user(another_patient)

    try:
        response = await api_client.get(
            f"/api/discharge-summaries/{summary.id}"
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_doctor_cannot_view_another_doctors_discharge_summary(
    api_client, db_session
):
    context = await create_test_context(db_session)

    summary = await create_existing_summary(db_session, context)

    another_doctor_user = await create_user(
        db_session, 3, context["hospital"].id
    )

    another_doctor = Doctor(
        user_id=another_doctor_user.id,
        department_id=context["doctor"].department_id,
        specialization="Cardiology",
        qualification="MBBS",
        experience=4,
        consultation_fee=600,
        is_active=True,
    )

    db_session.add(another_doctor)
    await db_session.flush()

    previous = set_authenticated_user(another_doctor_user)

    try:
        response = await api_client.get(
            f"/api/discharge-summaries/{summary.id}"
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_doctor_cannot_create_summary_for_another_hospital(
    api_client, db_session
):
    context = await create_test_context(db_session)

    another_hospital = await create_hospital(db_session)

    another_department = Department(
        name=f"Other Department {uuid.uuid4().hex[:6]}",
        description="Another hospital department",
        hospital_id=another_hospital.id,
        is_active=True,
    )
    db_session.add(another_department)
    await db_session.flush()

    another_patient_user = await create_user(
        db_session, 8, another_hospital.id
    )

    other_room = Room(
        hospital_id=another_hospital.id,
        room_number=f"R-{uuid.uuid4().hex[:6]}",
        room_type="GENERAL",
        floor_number=1,
        is_active=True,
    )
    db_session.add(other_room)
    await db_session.flush()

    other_bed = Bed(
        room_id=other_room.id,
        bed_number=f"B-{uuid.uuid4().hex[:6]}",
        bed_type="GENERAL",
        status="OCCUPIED",
        is_active=True,
    )
    db_session.add(other_bed)
    await db_session.flush()

    other_admission = Admission(
        patient_id=another_patient_user.id,
        bed_id=other_bed.id,
        admission_date=date.today(),
        reason="Treatment",
        status="ADMITTED",
        is_active=True,
    )
    db_session.add(other_admission)
    await db_session.flush()

    previous = set_authenticated_user(context["doctor_user"])

    try:
        response = await api_client.post(
            "/api/discharge-summaries/",
            json=valid_summary_payload(other_admission.id),
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_inactive_doctor_cannot_create_discharge_summary(
    api_client, db_session
):
    context = await create_test_context(db_session)

    context["doctor_user"].is_active = False
    await db_session.flush()

    previous = set_authenticated_user(context["doctor_user"])

    try:
        response = await api_client.post(
            "/api/discharge-summaries/",
            json=valid_summary_payload(context["admission"].id),
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_inactive_admission_cannot_have_discharge_summary(
    api_client, db_session
):
    context = await create_test_context(db_session)

    context["admission"].is_active = False
    await db_session.flush()

    previous = set_authenticated_user(context["doctor_user"])

    try:
        response = await api_client.post(
            "/api/discharge-summaries/",
            json=valid_summary_payload(context["admission"].id),
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_inactive_doctor_profile_cannot_create_discharge_summary(
    api_client, db_session
):
    context = await create_test_context(db_session)

    context["doctor"].is_active = False
    await db_session.flush()

    previous = set_authenticated_user(context["doctor_user"])

    try:
        response = await api_client.post(
            "/api/discharge-summaries/",
            json=valid_summary_payload(context["admission"].id),
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_database_rejects_duplicate_discharge_summary(
    db_session
):
    from sqlalchemy.exc import IntegrityError

    context = await create_test_context(db_session)

    await create_existing_summary(db_session, context)

    duplicate = DischargeSummary(
        admission_id=context["admission"].id,
        patient_id=context["patient_user"].id,
        doctor_id=context["doctor"].id,
        hospital_id=context["hospital"].id,
        final_diagnosis="Duplicate diagnosis",
        treatment_summary="Duplicate treatment",
        condition_at_discharge="STABLE",
        follow_up_instructions="Follow up",
        is_active=True,
    )

    db_session.add(duplicate)

    with pytest.raises(IntegrityError):
        await db_session.flush()

    await db_session.rollback()
