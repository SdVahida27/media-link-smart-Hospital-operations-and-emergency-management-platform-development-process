import uuid
from datetime import date, time

import pytest
from sqlalchemy import select, func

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
from app.models.medicine import Medicine
from app.models.medicine_dispensing import MedicineDispensing
from app.models.medicine_stock_transaction import MedicineStockTransaction
from app.models.pharmacist import Pharmacist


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
    uid = uuid.uuid4().hex[:12]

    user = User(
        username=f"dispensing_{uid}",
        email=f"dispensing_{uid}@example.com",
        password="test-password",
        role_id=role_id,
        hospital_id=hospital_id,
        is_active=True,
    )

    db_session.add(user)
    await db_session.flush()

    return user


async def create_dispensing_context(
    db_session,
    prescribed_quantity=10,
    already_dispensed=6,
):
    await create_role(db_session, 3, "Doctor")
    await create_role(db_session, 7, "Pharmacist")
    await create_role(db_session, 8, "Patient")

    uid = uuid.uuid4().hex[:8]

    hospital = Hospital(
        name=f"Dispensing Hospital {uid}",
        email=f"dispensing_{uid}@example.com",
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
        name=f"Dispensing Department {uid}",
        description="Dispensing test department",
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
    pharmacist_user = await create_user(db_session, 7, hospital.id)

    pharmacist = Pharmacist(
        user_id=pharmacist_user.id,
        qualification="D.Pharm",
        experience_years=2,
        is_active=True,
    )
    db_session.add(pharmacist)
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
        notes="Dispensing test record",
        is_active=True,
    )
    db_session.add(medical_record)
    await db_session.flush()

    prescription = Prescription(
        medical_record_id=medical_record.id,
        medicine_name="Paracetamol 650",
        prescribed_quantity=prescribed_quantity,
        dosage="650 mg",
        frequency="Twice daily",
        duration="5 days",
        instructions="After food",
        is_active=True,
    )
    db_session.add(prescription)
    await db_session.flush()

    medicine = Medicine(
        hospital_id=hospital.id,
        medicine_name="Paracetamol 650",
        unit="tablet",
        quantity=20,
        reorder_level=5,
        is_active=True,
    )
    db_session.add(medicine)
    await db_session.flush()

    if already_dispensed > 0:
        existing_dispensing = MedicineDispensing(
            prescription_id=prescription.id,
            patient_id=patient_user.id,
            medicine_id=medicine.id,
            quantity=already_dispensed,
            dispensed_by=pharmacist_user.id,
            dispensed_date=date.today(),
            status="DISPENSED",
            is_active=True,
        )
        db_session.add(existing_dispensing)
        await db_session.flush()

    return {
        "hospital": hospital,
        "doctor": doctor,
        "patient_user": patient_user,
        "pharmacist_user": pharmacist_user,
        "pharmacist": pharmacist,
        "medical_record": medical_record,
        "prescription": prescription,
        "medicine": medicine,
    }


def valid_dispensing_payload(context, quantity):
    return {
        "prescription_id": context["prescription"].id,
        "medicine_id": context["medicine"].id,
        "quantity": quantity,
        "dispensed_date": date.today().isoformat(),
        "remarks": "Prescription quantity limit test",
    }


@pytest.mark.asyncio
async def test_partial_dispensing_allows_remaining_quantity(
    api_client, db_session
):
    context = await create_dispensing_context(
        db_session,
        prescribed_quantity=10,
        already_dispensed=6,
    )

    previous = set_authenticated_user(context["pharmacist_user"])

    try:
        response = await api_client.post(
            "/api/medicine-dispensing/",
            json=valid_dispensing_payload(context, 4),
        )

        assert response.status_code == 200, response.text
        assert response.json()["quantity"] == 4

        await db_session.refresh(context["medicine"])
        assert context["medicine"].quantity == 16

        total_result = await db_session.execute(
            select(func.sum(MedicineDispensing.quantity)).where(
                MedicineDispensing.prescription_id
                == context["prescription"].id,
                MedicineDispensing.is_active.is_(True),
            )
        )
        assert total_result.scalar_one() == 10

        transaction_result = await db_session.execute(
            select(func.count(MedicineStockTransaction.id)).where(
                MedicineStockTransaction.medicine_id
                == context["medicine"].id,
            )
        )
        assert transaction_result.scalar_one() == 1

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_over_dispensing_is_rejected(
    api_client, db_session
):
    context = await create_dispensing_context(
        db_session,
        prescribed_quantity=10,
        already_dispensed=6,
    )

    previous = set_authenticated_user(context["pharmacist_user"])

    try:
        response = await api_client.post(
            "/api/medicine-dispensing/",
            json=valid_dispensing_payload(context, 5),
        )

        assert response.status_code == 409, response.text

        await db_session.refresh(context["medicine"])
        assert context["medicine"].quantity == 20

        total_result = await db_session.execute(
            select(func.sum(MedicineDispensing.quantity)).where(
                MedicineDispensing.prescription_id
                == context["prescription"].id,
                MedicineDispensing.is_active.is_(True),
            )
        )
        assert total_result.scalar_one() == 6

        transaction_result = await db_session.execute(
            select(func.count(MedicineStockTransaction.id)).where(
                MedicineStockTransaction.medicine_id
                == context["medicine"].id,
            )
        )
        assert transaction_result.scalar_one() == 0

    finally:
        restore_authenticated_user(previous)


@pytest.mark.asyncio
async def test_unknown_prescribed_quantity_blocks_dispensing(
    api_client, db_session
):
    context = await create_dispensing_context(
        db_session,
        prescribed_quantity=None,
        already_dispensed=0,
    )

    previous = set_authenticated_user(context["pharmacist_user"])

    try:
        response = await api_client.post(
            "/api/medicine-dispensing/",
            json=valid_dispensing_payload(context, 1),
        )

        assert response.status_code == 409, response.text

        await db_session.refresh(context["medicine"])
        assert context["medicine"].quantity == 20

        dispensing_result = await db_session.execute(
            select(func.count(MedicineDispensing.id)).where(
                MedicineDispensing.prescription_id
                == context["prescription"].id,
            )
        )
        assert dispensing_result.scalar_one() == 0

    finally:
        restore_authenticated_user(previous)

@pytest.mark.asyncio
async def test_inactive_pharmacist_cannot_dispense(
    api_client, db_session
):
    context = await create_dispensing_context(
        db_session,
        prescribed_quantity=10,
        already_dispensed=0,
    )

    context["pharmacist"].is_active = False
    await db_session.flush()

    previous = set_authenticated_user(context["pharmacist_user"])

    try:
        response = await api_client.post(
            "/api/medicine-dispensing/",
            json=valid_dispensing_payload(context, 1),
        )

        assert response.status_code == 403, response.text

        await db_session.refresh(context["medicine"])
        assert context["medicine"].quantity == 20

        result = await db_session.execute(
            select(func.count(MedicineDispensing.id)).where(
                MedicineDispensing.prescription_id
                == context["prescription"].id,
            )
        )
        assert result.scalar_one() == 0

    finally:
        restore_authenticated_user(previous)
