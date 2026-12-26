
from datetime import date

import pytest
from sqlalchemy import select

from app.main import app
from app.core.auth import get_current_user

from app.models.user import User
from app.models.hospital import Hospital
from app.models.role import Role
from app.models.medicine import Medicine
from app.models.medicine_reorder_request import MedicineReorderRequest
from app.models.pharmacist import Pharmacist
from app.models.medicine_stock_transaction import MedicineStockTransaction
from app.models.medicine_reorder_receipt import MedicineReorderReceipt


@pytest.mark.asyncio
async def test_hospital_admin_can_create_reorder_request(
    api_client, db_session
):
    hospital = Hospital(
        name="Test Hospital",
        email="testhospital@example.com",
        phone="9000000001",
        address="Test Street",
        city="Guntur",
        state="Andhra Pradesh",
        country="India",
        pincode="522001",
    )

    role = Role(id=2, name="Hospital Admin")

    db_session.add_all([hospital, role])
    await db_session.flush()

    admin = User(
        username="test_admin",
        email="test_admin@example.com",
        password="test_password",
        role_id=2,
        hospital_id=hospital.id,
        is_active=True,
    )

    medicine = Medicine(
        hospital_id=hospital.id,
        medicine_name="Test Paracetamol",
        unit="Tablets",
        quantity=5,
        reorder_level=10,
        is_active=True,
    )

    db_session.add_all([admin, medicine])
    await db_session.flush()

    medicine_id = medicine.id
    admin_id = admin.id

    previous_override = app.dependency_overrides.get(get_current_user)

    async def override_current_user():
        return admin

    app.dependency_overrides[get_current_user] = override_current_user

    try:
        response = await api_client.post(
            "/api/medicine-reorder/",
            json={
                "medicine_id": medicine_id,
                "requested_quantity": 20,
                "reason": "Stock is below reorder level",
                "requested_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 200, response.text

        response_data = response.json()

        assert response_data["medicine_id"] == medicine_id
        assert response_data["requested_quantity"] == 20
        assert response_data["status"] == "PENDING"
        assert response_data["requested_by"] == admin_id
        assert response_data["is_active"] is True

        result = await db_session.execute(
            select(MedicineReorderRequest).where(
                MedicineReorderRequest.id == response_data["id"]
            )
        )

        saved_request = result.scalar_one_or_none()

        assert saved_request is not None
        assert saved_request.medicine_id == medicine_id
        assert saved_request.requested_quantity == 20

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_override


@pytest.mark.asyncio
async def test_hospital_admin_can_approve_own_hospital_request(
    api_client, db_session
):
    hospital = Hospital(
        name="Approval Test Hospital",
        email="approval_hospital@example.com",
        phone="9000000002",
        address="Test Street",
        city="Guntur",
        state="Andhra Pradesh",
        country="India",
        pincode="522001",
    )

    role = Role(id=2, name="Hospital Admin")

    db_session.add_all([hospital, role])
    await db_session.flush()

    admin = User(
        username="approval_admin",
        email="approval_admin@example.com",
        password="test_password",
        role_id=2,
        hospital_id=hospital.id,
        is_active=True,
    )

    medicine = Medicine(
        hospital_id=hospital.id,
        medicine_name="Approval Test Medicine",
        unit="Tablets",
        quantity=2,
        reorder_level=10,
        is_active=True,
    )

    db_session.add_all([admin, medicine])
    await db_session.flush()

    reorder_request = MedicineReorderRequest(
        medicine_id=medicine.id,
        requested_quantity=25,
        reason="Low stock",
        status="PENDING",
        requested_by=admin.id,
        requested_date=date.today(),
        is_active=True,
    )

    db_session.add(reorder_request)
    await db_session.flush()

    request_id = reorder_request.id
    admin_id = admin.id

    previous_override = app.dependency_overrides.get(get_current_user)

    async def override_current_user():
        return admin

    app.dependency_overrides[get_current_user] = override_current_user

    try:
        response = await api_client.patch(
            f"/api/medicine-reorder/{request_id}/status",
            json={"status": "APPROVED"},
        )

        assert response.status_code == 200, response.text
        assert response.json()["status"] == "APPROVED"

        result = await db_session.execute(
            select(
                MedicineReorderRequest.status,
                MedicineReorderRequest.approved_by,
                MedicineReorderRequest.approved_date,
            ).where(MedicineReorderRequest.id == request_id)
        )

        saved_status, approved_by, approved_date = result.one()

        assert saved_status == "APPROVED"
        assert approved_by == admin_id
        assert approved_date == date.today()

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_override


@pytest.mark.asyncio
async def test_other_hospital_admin_cannot_approve_request(
    api_client, db_session
):
    hospital1 = Hospital(
        name="Request Hospital",
        email="request_hospital@example.com",
        phone="9000000003",
        address="Street 1",
        city="Guntur",
        state="Andhra Pradesh",
        country="India",
        pincode="522001",
    )

    hospital2 = Hospital(
        name="Other Hospital",
        email="other_hospital@example.com",
        phone="9000000004",
        address="Street 2",
        city="Guntur",
        state="Andhra Pradesh",
        country="India",
        pincode="522002",
    )

    role = Role(id=2, name="Hospital Admin")

    db_session.add_all([hospital1, hospital2, role])
    await db_session.flush()

    request_admin = User(
        username="request_admin",
        email="request_admin@example.com",
        password="test_password",
        role_id=2,
        hospital_id=hospital1.id,
        is_active=True,
    )

    other_admin = User(
        username="other_admin",
        email="other_admin@example.com",
        password="test_password",
        role_id=2,
        hospital_id=hospital2.id,
        is_active=True,
    )

    medicine = Medicine(
        hospital_id=hospital1.id,
        medicine_name="Cross Hospital Medicine",
        unit="Tablets",
        quantity=3,
        reorder_level=10,
        is_active=True,
    )

    db_session.add_all([request_admin, other_admin, medicine])
    await db_session.flush()

    reorder_request = MedicineReorderRequest(
        medicine_id=medicine.id,
        requested_quantity=20,
        reason="Low stock",
        status="PENDING",
        requested_by=request_admin.id,
        requested_date=date.today(),
        is_active=True,
    )

    db_session.add(reorder_request)
    await db_session.flush()

    request_id = reorder_request.id

    previous_override = app.dependency_overrides.get(get_current_user)

    async def override_current_user():
        return other_admin

    app.dependency_overrides[get_current_user] = override_current_user

    try:
        response = await api_client.patch(
            f"/api/medicine-reorder/{request_id}/status",
            json={"status": "APPROVED"},
        )

        assert response.status_code == 404

        result = await db_session.execute(
            select(MedicineReorderRequest.status).where(
                MedicineReorderRequest.id == request_id
            )
        )

        assert result.scalar_one() == "PENDING"

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_override


@pytest.mark.asyncio
async def test_pharmacist_receives_delivery_and_stock_updates(
    api_client, db_session
):
    hospital = Hospital(
        name="Delivery Test Hospital",
        email="delivery_hospital@example.com",
        phone="9000000005",
        address="Test Street",
        city="Guntur",
        state="Andhra Pradesh",
        country="India",
        pincode="522003",
    )

    role = Role(id=7, name="Pharmacist")

    db_session.add_all([hospital, role])
    await db_session.flush()

    pharmacist_user = User(
        username="delivery_pharmacist",
        email="delivery_pharmacist@example.com",
        password="test_password",
        role_id=7,
        hospital_id=hospital.id,
        is_active=True,
    )

    db_session.add(pharmacist_user)
    await db_session.flush()

    pharmacist_profile = Pharmacist(
        user_id=pharmacist_user.id,
        qualification="B.Pharmacy",
        experience_years=2,
        is_active=True,
    )

    medicine = Medicine(
        hospital_id=hospital.id,
        medicine_name="Delivery Test Medicine",
        unit="Tablets",
        quantity=5,
        reorder_level=10,
        is_active=True,
    )

    db_session.add_all([pharmacist_profile, medicine])
    await db_session.flush()

    reorder_request = MedicineReorderRequest(
        medicine_id=medicine.id,
        requested_quantity=20,
        reason="Low stock",
        status="APPROVED",
        requested_by=pharmacist_user.id,
        approved_by=pharmacist_user.id,
        requested_date=date.today(),
        approved_date=date.today(),
        is_active=True,
    )

    db_session.add(reorder_request)
    await db_session.flush()

    medicine_id = medicine.id
    request_id = reorder_request.id
    pharmacist_id = pharmacist_user.id

    previous_override = app.dependency_overrides.get(get_current_user)

    async def override_current_user():
        return pharmacist_user

    app.dependency_overrides[get_current_user] = override_current_user

    try:
        response = await api_client.post(
            f"/api/medicine-reorder/{request_id}/receive",
            json={
                "quantity_received": 8,
                "received_date": date.today().isoformat(),
                "remarks": "First partial delivery",
            },
        )

        assert response.status_code == 200, response.text

        receipt_data = response.json()

        assert receipt_data["quantity_received"] == 8
        assert receipt_data["reorder_request_id"] == request_id
        assert receipt_data["received_by"] == pharmacist_id

        result = await db_session.execute(
            select(Medicine.quantity).where(
                Medicine.id == medicine_id
            )
        )
        assert result.scalar_one() == 13

        result = await db_session.execute(
            select(MedicineReorderRequest.status).where(
                MedicineReorderRequest.id == request_id
            )
        )
        assert result.scalar_one() == "PARTIALLY_RECEIVED"

        result = await db_session.execute(
            select(MedicineReorderReceipt).where(
                MedicineReorderReceipt.id == receipt_data["id"]
            )
        )
        receipt = result.scalar_one_or_none()

        assert receipt is not None
        assert receipt.quantity_received == 8

        result = await db_session.execute(
            select(MedicineStockTransaction).where(
                MedicineStockTransaction.id == receipt.stock_transaction_id
            )
        )
        transaction = result.scalar_one_or_none()

        assert transaction is not None
        assert transaction.transaction_type == "IN"
        assert transaction.quantity == 8
        assert transaction.medicine_id == medicine_id
        assert transaction.performed_by == pharmacist_id

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_override


@pytest.mark.asyncio
async def test_pharmacist_cannot_receive_more_than_requested(
    api_client, db_session
):
    hospital = Hospital(
        name="Overdelivery Test Hospital",
        email="overdelivery@example.com",
        phone="9000000006",
        address="Test Street",
        city="Guntur",
        state="Andhra Pradesh",
        country="India",
        pincode="522004",
    )

    role = Role(id=7, name="Pharmacist")

    db_session.add_all([hospital, role])
    await db_session.flush()

    pharmacist_user = User(
        username="overdelivery_pharmacist",
        email="overdelivery_pharmacist@example.com",
        password="test_password",
        role_id=7,
        hospital_id=hospital.id,
        is_active=True,
    )

    medicine = Medicine(
        hospital_id=hospital.id,
        medicine_name="Overdelivery Test Medicine",
        unit="Tablets",
        quantity=5,
        reorder_level=10,
        is_active=True,
    )

    db_session.add_all([pharmacist_user, medicine])
    await db_session.flush()

    pharmacist_profile = Pharmacist(
        user_id=pharmacist_user.id,
        qualification="B.Pharmacy",
        experience_years=1,
        is_active=True,
    )

    reorder_request = MedicineReorderRequest(
        medicine_id=medicine.id,
        requested_quantity=10,
        reason="Low stock",
        status="APPROVED",
        requested_by=pharmacist_user.id,
        approved_by=pharmacist_user.id,
        requested_date=date.today(),
        approved_date=date.today(),
        is_active=True,
    )

    db_session.add_all([pharmacist_profile, reorder_request])
    await db_session.flush()

    medicine_id = medicine.id
    request_id = reorder_request.id

    previous_override = app.dependency_overrides.get(get_current_user)

    async def override_current_user():
        return pharmacist_user

    app.dependency_overrides[get_current_user] = override_current_user

    try:
        response = await api_client.post(
            f"/api/medicine-reorder/{request_id}/receive",
            json={
                "quantity_received": 11,
                "received_date": date.today().isoformat(),
                "remarks": "Excess delivery test",
            },
        )

        assert response.status_code == 400, response.text

        # Verify stock using a fresh SQL query
        result = await db_session.execute(
            select(Medicine.quantity).where(
                Medicine.id == medicine_id
            )
        )
        assert result.scalar_one() == 5

        # Verify request status
        result = await db_session.execute(
            select(MedicineReorderRequest.status).where(
                MedicineReorderRequest.id == request_id
            )
        )
        assert result.scalar_one() == "APPROVED"

        # No receipt should be created
        result = await db_session.execute(
            select(MedicineReorderReceipt.id).where(
                MedicineReorderReceipt.reorder_request_id == request_id
            )
        )
        assert result.scalars().all() == []

        # No stock transaction should be created
        result = await db_session.execute(
            select(MedicineStockTransaction.id).where(
                MedicineStockTransaction.medicine_id == medicine_id
            )
        )
        assert result.scalars().all() == []

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_override
