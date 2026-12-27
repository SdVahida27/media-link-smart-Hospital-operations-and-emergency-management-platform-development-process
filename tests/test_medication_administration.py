import uuid
from datetime import date, datetime, time, timedelta, timezone

import pytest

from app.main import app
from app.core.auth import get_current_user

from app.models.user import User
from app.models.role import Role
from app.models.hospital import Hospital
from app.models.department import Department
from app.models.nurse import Nurse
from app.models.doctor import Doctor
from app.models.appointment import Appointment
from app.models.medical_record import MedicalRecord
from app.models.prescription import Prescription
from app.models.medicine import Medicine
from app.models.medicine_dispensing import MedicineDispensing
from app.models.room import Room
from app.models.bed import Bed
from app.models.admission import Admission
from app.models.medication_administration import MedicationAdministration


# ============================================================
# AUTH HELPERS
# ============================================================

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


# ============================================================
# COMMON SETUP
# ============================================================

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
        name=f"MAR Hospital {uid}",
        email=f"mar_{uid}@example.com",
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
    uid = uuid.uuid4().hex[:12]

    user = User(
        username=f"mar_user_{uid}",
        email=f"mar_{uid}@example.com",
        password="test-password",
        role_id=role_id,
        hospital_id=hospital_id,
        is_active=True,
    )

    db_session.add(user)
    await db_session.flush()

    return user


# ============================================================
# COMPLETE MAR TEST SETUP
# ============================================================

async def create_mar_setup(db_session):
    hospital = await create_hospital(db_session)

    await create_role(db_session, 2, "Hospital Admin")
    await create_role(db_session, 3, "Doctor")
    await create_role(db_session, 4, "Nurse")
    await create_role(db_session, 7, "Pharmacist")
    await create_role(db_session, 8, "Patient")

    nurse_user = await create_user(
        db_session, 4, hospital.id
    )

    doctor_user = await create_user(
        db_session, 3, hospital.id
    )

    patient_user = await create_user(
        db_session, 8, hospital.id
    )

    pharmacist_user = await create_user(
        db_session, 7, hospital.id
    )

    department = Department(
        name=f"MAR Department {uuid.uuid4().hex[:6]}",
        description="MAR test department",
        hospital_id=hospital.id,
        is_active=True,
    )

    db_session.add(department)
    await db_session.flush()

    nurse = Nurse(
        user_id=nurse_user.id,
        department_id=department.id,
        qualification="B.Sc Nursing",
        experience=3,
        is_active=True,
    )

    doctor = Doctor(
        user_id=doctor_user.id,
        department_id=department.id,
        specialization="General Medicine",
        qualification="MBBS",
        experience=5,
        consultation_fee=300,
        is_active=True,
    )

    db_session.add_all([nurse, doctor])
    await db_session.flush()

    appointment = Appointment(
        patient_id=patient_user.id,
        doctor_id=doctor.id,
        appointment_date=date.today(),
        appointment_time=time(10, 0),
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
        treatment="Medication prescribed",
        notes="MAR test record",
        is_active=True,
    )

    db_session.add(medical_record)
    await db_session.flush()

    prescription = Prescription(
        medical_record_id=medical_record.id,
        medicine_name="MAR Paracetamol",
        dosage="500 mg",
        frequency="Twice daily",
        duration="3 days",
        instructions="After food",
        is_active=True,
    )

    medicine = Medicine(
        hospital_id=hospital.id,
        medicine_name="MAR Paracetamol",
        unit="Tablets",
        quantity=20,
        reorder_level=5,
        is_active=True,
    )

    db_session.add_all([prescription, medicine])
    await db_session.flush()

    dispensing = MedicineDispensing(
        prescription_id=prescription.id,
        patient_id=patient_user.id,
        medicine_id=medicine.id,
        quantity=6,
        dispensed_by=pharmacist_user.id,
        dispensed_date=date.today(),
        status="DISPENSED",
        is_active=True,
    )

    room = Room(
        hospital_id=hospital.id,
        room_number=f"MAR-{uuid.uuid4().hex[:6]}",
        room_type="GENERAL",
        floor_number=1,
        is_active=True,
    )

    db_session.add_all([dispensing, room])
    await db_session.flush()

    bed = Bed(
        room_id=room.id,
        bed_number=f"BED-{uuid.uuid4().hex[:6]}",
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
        status="ADMITTED",
        is_active=True,
    )

    db_session.add(admission)
    await db_session.flush()

    return {
        "hospital": hospital,
        "nurse": nurse,
        "nurse_user": nurse_user,
        "doctor": doctor,
        "doctor_user": doctor_user,
        "patient_user": patient_user,
        "prescription": prescription,
        "medicine": medicine,
        "dispensing": dispensing,
        "admission": admission,
    }


# ============================================================
# VALID PAYLOAD
# ============================================================

def valid_mar_payload(setup):
    now = datetime.now(timezone.utc)

    return {
        "prescription_id": setup["prescription"].id,
        "dispensing_id": setup["dispensing"].id,
        "admission_id": setup["admission"].id,
        "scheduled_at": (
            now - timedelta(minutes=30)
        ).isoformat(),
        "administered_at": (
            now - timedelta(minutes=10)
        ).isoformat(),
        "dose": "500 mg",
        "status": "GIVEN",
        "reason": None,
        "remarks": "Medicine administered successfully",
    }


# ============================================================
# TEST 1: NURSE CAN RECORD GIVEN MEDICATION
# ============================================================

@pytest.mark.asyncio
async def test_nurse_can_record_medication_administration(
    api_client,
    db_session,
):
    setup = await create_mar_setup(db_session)

    previous = set_authenticated_user(setup["nurse_user"])

    try:
        response = await api_client.post(
            "/api/medication-administrations/",
            json=valid_mar_payload(setup),
        )

        assert response.status_code == 201, response.text

        data = response.json()

        assert data["patient_id"] == setup["patient_user"].id
        assert data["nurse_id"] == setup["nurse"].id
        assert data["medicine_id"] == setup["medicine"].id
        assert data["prescription_id"] == setup["prescription"].id
        assert data["status"] == "GIVEN"
        assert data["dose"] == "500 mg"
        assert data["is_active"] is True

    finally:
        restore_authenticated_user(previous)


# ============================================================
# TEST 2: MAR MUST NOT REDUCE STOCK AGAIN
# ============================================================

@pytest.mark.asyncio
async def test_mar_does_not_reduce_medicine_stock(
    api_client,
    db_session,
):
    setup = await create_mar_setup(db_session)

    original_quantity = setup["medicine"].quantity

    previous = set_authenticated_user(setup["nurse_user"])

    try:
        response = await api_client.post(
            "/api/medication-administrations/",
            json=valid_mar_payload(setup),
        )

        assert response.status_code == 201, response.text

        await db_session.refresh(setup["medicine"])

        assert setup["medicine"].quantity == original_quantity

    finally:
        restore_authenticated_user(previous)


# ============================================================
# TEST 3: NON-NURSE CANNOT CREATE MAR
# ============================================================

@pytest.mark.asyncio
async def test_non_nurse_cannot_create_medication_administration(
    api_client,
    db_session,
):
    setup = await create_mar_setup(db_session)

    previous = set_authenticated_user(setup["patient_user"])

    try:
        response = await api_client.post(
            "/api/medication-administrations/",
            json=valid_mar_payload(setup),
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous)


# ============================================================
# TEST 4: OTHER HOSPITAL PATIENT CANNOT BE USED
# ============================================================

@pytest.mark.asyncio
async def test_nurse_cannot_use_other_hospital_admission(
    api_client,
    db_session,
):
    setup = await create_mar_setup(db_session)

    other_hospital = await create_hospital(db_session)

    other_patient = await create_user(
        db_session,
        8,
        other_hospital.id,
    )

    other_room = Room(
        hospital_id=other_hospital.id,
        room_number=f"OTHER-{uuid.uuid4().hex[:6]}",
        room_type="GENERAL",
        floor_number=1,
        is_active=True,
    )

    db_session.add(other_room)
    await db_session.flush()

    other_bed = Bed(
        room_id=other_room.id,
        bed_number=f"OTHER-{uuid.uuid4().hex[:6]}",
        bed_type="GENERAL",
        status="OCCUPIED",
        is_active=True,
    )

    db_session.add(other_bed)
    await db_session.flush()

    other_admission = Admission(
        patient_id=other_patient.id,
        bed_id=other_bed.id,
        admission_date=date.today(),
        status="ADMITTED",
        is_active=True,
    )

    db_session.add(other_admission)
    await db_session.flush()

    payload = valid_mar_payload(setup)
    payload["admission_id"] = other_admission.id

    previous = set_authenticated_user(setup["nurse_user"])

    try:
        response = await api_client.post(
            "/api/medication-administrations/",
            json=payload,
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous)


# ============================================================
# TEST 5: REASON REQUIRED WHEN MEDICINE NOT GIVEN
# ============================================================

@pytest.mark.asyncio
async def test_mar_requires_reason_when_medicine_not_given(
    api_client,
    db_session,
):
    setup = await create_mar_setup(db_session)

    payload = valid_mar_payload(setup)
    payload["status"] = "NOT_GIVEN"
    payload["administered_at"] = None
    payload["reason"] = None

    previous = set_authenticated_user(setup["nurse_user"])

    try:
        response = await api_client.post(
            "/api/medication-administrations/",
            json=payload,
        )

        assert response.status_code == 422

    finally:
        restore_authenticated_user(previous)


# ============================================================
# TEST 6: INACTIVE NURSE CANNOT CREATE MAR
# ============================================================

@pytest.mark.asyncio
async def test_inactive_nurse_cannot_create_mar(
    api_client,
    db_session,
):
    setup = await create_mar_setup(db_session)

    setup["nurse"].is_active = False
    await db_session.flush()

    previous = set_authenticated_user(setup["nurse_user"])

    try:
        response = await api_client.post(
            "/api/medication-administrations/",
            json=valid_mar_payload(setup),
        )

        assert response.status_code == 403

    finally:
        restore_authenticated_user(previous)


# ============================================================
# TEST 7: INACTIVE ADMISSION CANNOT BE USED
# ============================================================

@pytest.mark.asyncio
async def test_inactive_admission_cannot_be_used_for_mar(
    api_client,
    db_session,
):
    setup = await create_mar_setup(db_session)

    setup["admission"].is_active = False
    await db_session.flush()

    previous = set_authenticated_user(setup["nurse_user"])

    try:
        response = await api_client.post(
            "/api/medication-administrations/",
            json=valid_mar_payload(setup),
        )

        assert response.status_code == 404

    finally:
        restore_authenticated_user(previous)