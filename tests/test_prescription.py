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
from app.models.appointment import Appointment
from app.models.medical_record import MedicalRecord
from app.models.prescription import Prescription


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


async def create_user(db_session, role_id, hospital_id):
    uid = uuid.uuid4().hex[:10]
    user = User(
        username=f"prescription_{uid}",
        email=f"prescription_{uid}@example.com",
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
    await create_role(db_session, 8, "Patient")

    uid = uuid.uuid4().hex[:8]
    hospital = Hospital(
        name=f"Prescription Hospital {uid}",
        email=f"prescription_{uid}@example.com",
        phone=f"9{uuid.uuid4().int % 10000000000:010d}",
        address="Test Address",
        city="Guntur",
        state="Andhra Pradesh",
        country="India",
        pincode="522001",
    )
    db_session.add(hospital)
    await db_session.flush()

    department = Department(
        name=f"Prescription Department {uid}",
        description="Prescription test department",
        hospital_id=hospital.id,
        is_active=True,
    )
    db_session.add(department)
    await db_session.flush()

    doctor_user = await create_user(db_session, 3, hospital.id)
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

    patient_user = await create_user(db_session, 8, hospital.id)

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
        notes="Prescription test record",
        is_active=True,
    )
    db_session.add(medical_record)
    await db_session.flush()

    return {
        "hospital": hospital,
        "department": department,
        "doctor_user": doctor_user,
        "doctor": doctor,
        "patient_user": patient_user,
        "medical_record": medical_record,
    }


def valid_prescription_payload(medical_record_id):
    return {
        "medical_record_id": medical_record_id,
        "medicine_name": "Paracetamol 650",
        "prescribed_quantity": 10,
        "dosage": "650 mg",
        "frequency": "Twice daily",
        "duration": "5 days",
        "instructions": "After food",
    }


@pytest.mark.asyncio
async def test_doctor_can_create_prescription(api_client, db_session):
    context = await create_test_context(db_session)
    previous = set_authenticated_user(context["doctor_user"])

    try:
        response = await api_client.post(
            "/api/prescriptions/",
            json=valid_prescription_payload(context["medical_record"].id),
        )

        assert response.status_code == 201
        data = response.json()
        assert data["medical_record_id"] == context["medical_record"].id
        assert data["medicine_name"] == "Paracetamol 650"
        assert data["is_active"] is True

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_doctor_cannot_create_prescription_for_another_doctor_record(
    api_client, db_session
):
    context = await create_test_context(db_session)

    another_doctor_user = await create_user(
        db_session, 3, context["hospital"].id
    )
    another_doctor = Doctor(
        user_id=another_doctor_user.id,
        department_id=context["department"].id,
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
        response = await api_client.post(
            "/api/prescriptions/",
            json=valid_prescription_payload(context["medical_record"].id),
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_inactive_doctor_cannot_create_prescription(
    api_client, db_session
):
    context = await create_test_context(db_session)
    context["doctor"].is_active = False
    await db_session.flush()

    previous = set_authenticated_user(context["doctor_user"])

    try:
        response = await api_client.post(
            "/api/prescriptions/",
            json=valid_prescription_payload(context["medical_record"].id),
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous)

@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("medicine_name", "   "),
        ("dosage", ""),
        ("frequency", " "),
        ("duration", ""),
        ("medical_record_id", 0),
        ("unexpected_field", "not-allowed"),
    ],
)
@pytest.mark.asyncio
async def test_invalid_prescription_payload_is_rejected(
    api_client, db_session, field, value
):
    context = await create_test_context(db_session)

    payload = valid_prescription_payload(
        context["medical_record"].id
    )
    payload[field] = value

    previous = set_authenticated_user(context["doctor_user"])

    try:
        response = await api_client.post(
            "/api/prescriptions/",
            json=payload,
        )
        assert response.status_code == 422

    finally:
        restore_authenticated_user(previous)

from app.models.medicine import Medicine
from app.models.medicine_dispensing import MedicineDispensing


async def create_prescription_with_dispensing(db_session, context):
    await create_role(db_session, 7, "Pharmacist")

    prescription = Prescription(
        medical_record_id=context["medical_record"].id,
        medicine_name="Paracetamol 650",
        dosage="650 mg",
        frequency="Twice daily",
        duration="5 days",
        instructions="After food",
        is_active=True,
    )
    db_session.add(prescription)
    await db_session.flush()

    medicine = Medicine(
        hospital_id=context["hospital"].id,
        medicine_name="Paracetamol 650",
        unit="tablet",
        quantity=9,
        reorder_level=2,
        is_active=True,
    )
    db_session.add(medicine)
    await db_session.flush()

    pharmacist_user = await create_user(
        db_session, 7, context["hospital"].id
    )

    dispensing = MedicineDispensing(
        prescription_id=prescription.id,
        patient_id=context["patient_user"].id,
        medicine_id=medicine.id,
        quantity=1,
        dispensed_by=pharmacist_user.id,
        dispensed_date=date.today(),
        status="DISPENSED",
        is_active=True,
    )
    db_session.add(dispensing)
    await db_session.flush()

    return prescription


@pytest.mark.asyncio
async def test_doctor_can_update_undispensed_prescription(
    api_client, db_session
):
    context = await create_test_context(db_session)

    prescription = Prescription(
        medical_record_id=context["medical_record"].id,
        medicine_name="Paracetamol 650",
        dosage="650 mg",
        frequency="Twice daily",
        duration="5 days",
        is_active=True,
    )
    db_session.add(prescription)
    await db_session.flush()

    previous = set_authenticated_user(context["doctor_user"])

    try:
        response = await api_client.put(
            f"/api/prescriptions/{prescription.id}",
            json={"dosage": "500 mg"},
        )

        assert response.status_code == 200
        assert response.json()["dosage"] == "500 mg"

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_dispensed_prescription_cannot_be_updated(
    api_client, db_session
):
    context = await create_test_context(db_session)

    prescription = await create_prescription_with_dispensing(
        db_session, context
    )

    previous = set_authenticated_user(context["doctor_user"])

    try:
        response = await api_client.put(
            f"/api/prescriptions/{prescription.id}",
            json={"dosage": "500 mg"},
        )

        assert response.status_code == 409

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_dispensed_prescription_cannot_be_deleted(
    api_client, db_session
):
    context = await create_test_context(db_session)

    prescription = await create_prescription_with_dispensing(
        db_session, context
    )

    previous = set_authenticated_user(context["doctor_user"])

    try:
        response = await api_client.delete(
            f"/api/prescriptions/{prescription.id}"
        )

        assert response.status_code == 409
        assert prescription.is_active is True

    finally:
        restore_authenticated_user(previous)

@pytest.mark.asyncio
async def test_patient_can_only_list_own_prescriptions(
    api_client, db_session
):
    context = await create_test_context(db_session)

    # Create a prescription for the logged-in patient.
    own_prescription = Prescription(
        medical_record_id=context["medical_record"].id,
        medicine_name="Own Patient Medicine",
        prescribed_quantity=10,
        dosage="500 mg",
        frequency="Once daily",
        duration="5 days",
        instructions="After food",
        is_active=True,
    )

    second_own_prescription = Prescription(
        medical_record_id=context["medical_record"].id,
        medicine_name="Second Own Medicine",
        prescribed_quantity=5,
        dosage="250 mg",
        frequency="Twice daily",
        duration="3 days",
        instructions="After food",
        is_active=True,
    )

    # Create another patient in the same hospital.
    other_patient = await create_user(
        db_session,
        8,
        context["hospital"].id,
    )

    other_appointment = Appointment(
        patient_id=other_patient.id,
        doctor_id=context["doctor"].id,
        appointment_date=date.today(),
        appointment_time=time(11, 0),
        reason="Another patient checkup",
        status="Completed",
        is_active=True,
    )
    db_session.add(other_appointment)
    await db_session.flush()

    other_record = MedicalRecord(
        appointment_id=other_appointment.id,
        patient_id=other_patient.id,
        doctor_id=context["doctor"].id,
        symptoms="Headache",
        diagnosis="Test diagnosis",
        treatment="Test treatment",
        notes="Other patient record",
        is_active=True,
    )
    db_session.add(other_record)
    await db_session.flush()

    other_prescription = Prescription(
        medical_record_id=other_record.id,
        medicine_name="Other Patient Medicine",
        prescribed_quantity=3,
        dosage="100 mg",
        frequency="Once daily",
        duration="3 days",
        instructions="After food",
        is_active=True,
    )

    db_session.add_all([
        own_prescription,
        second_own_prescription,
        other_prescription,
    ])
    await db_session.flush()

    expected_ids = {
        own_prescription.id,
        second_own_prescription.id,
    }

    previous = set_authenticated_user(context["patient_user"])

    try:
        response = await api_client.get("/api/prescriptions/")

        assert response.status_code == 200, response.text

        returned_ids = {
            item["id"] for item in response.json()
        }

        assert returned_ids == expected_ids
        assert other_prescription.id not in returned_ids

    finally:
        restore_authenticated_user(previous)
