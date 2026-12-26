
from datetime import date, timedelta

import pytest
from sqlalchemy import select, func

from app.main import app
from app.core.auth import get_current_user

from app.models.user import User
from app.models.hospital import Hospital
from app.models.role import Role
from app.models.medicine import Medicine
from app.models.pharmacist import Pharmacist
from app.models.medicine_stock_transaction import MedicineStockTransaction
from app.models.notification import Notification


# ============================================================
# COMMON TEST SETUP
# ============================================================

async def create_stock_setup(
    db_session,
    role_id=2,
    pharmacist_active=True,
):
    hospital = Hospital(
        name="Stock Test Hospital",
        email="stock_hospital@example.com",
        phone="9000000101",
        address="Test Street",
        city="Guntur",
        state="Andhra Pradesh",
        country="India",
        pincode="522001",
    )

    role = Role(
        id=role_id,
        name="Hospital Admin" if role_id == 2 else "Pharmacist",
    )

    db_session.add_all([hospital, role])
    await db_session.flush()

    user = User(
        username="stock_test_user",
        email="stock_test_user@example.com",
        password="test_password",
        role_id=role_id,
        hospital_id=hospital.id,
        is_active=True,
    )

    medicine = Medicine(
        hospital_id=hospital.id,
        medicine_name="Stock Test Paracetamol",
        unit="Tablets",
        quantity=10,
        reorder_level=5,
        is_active=True,
    )

    db_session.add_all([user, medicine])
    await db_session.flush()

    if role_id == 7:
        pharmacist = Pharmacist(
            user_id=user.id,
            qualification="D.Pharm",
            experience_years=2,
            license_number="STOCK-LICENSE-001",
            is_active=pharmacist_active,
        )

        db_session.add(pharmacist)
        await db_session.flush()

    return hospital, user, medicine


def override_user(user):
    previous_override = app.dependency_overrides.get(
        get_current_user
    )

    async def override_current_user():
        return user

    app.dependency_overrides[get_current_user] = (
        override_current_user
    )

    return previous_override


def restore_user(previous_override):
    if previous_override is None:
        app.dependency_overrides.pop(
            get_current_user,
            None,
        )
    else:
        app.dependency_overrides[get_current_user] = (
            previous_override
        )


# ============================================================
# TEST 1: HOSPITAL ADMIN CAN ADD STOCK
# ============================================================

@pytest.mark.asyncio
async def test_hospital_admin_can_add_stock(
    api_client,
    db_session,
):
    hospital, admin, medicine = await create_stock_setup(
        db_session,
        role_id=2,
    )

    medicine_id = medicine.id
    previous_override = override_user(admin)

    try:
        response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine_id,
                "transaction_type": "IN",
                "quantity": 20,
                "reason": "New stock received",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 200, response.text

        data = response.json()

        assert data["medicine_id"] == medicine_id
        assert data["transaction_type"] == "IN"
        assert data["quantity"] == 20
        assert data["performed_by"] == admin.id
        assert data["is_active"] is True

        await db_session.refresh(medicine)

        assert medicine.quantity == 30

    finally:
        restore_user(previous_override)


# ============================================================
# TEST 2: HOSPITAL ADMIN CAN REDUCE STOCK
# ============================================================

@pytest.mark.asyncio
async def test_hospital_admin_can_reduce_stock(
    api_client,
    db_session,
):
    hospital, admin, medicine = await create_stock_setup(
        db_session,
        role_id=2,
    )

    medicine_id = medicine.id
    previous_override = override_user(admin)

    try:
        response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine_id,
                "transaction_type": "OUT",
                "quantity": 4,
                "reason": "Medicine issued",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 200, response.text
        assert response.json()["transaction_type"] == "OUT"

        await db_session.refresh(medicine)

        assert medicine.quantity == 6

    finally:
        restore_user(previous_override)


# ============================================================
# TEST 3: PHARMACIST CAN ADD STOCK
# ============================================================

@pytest.mark.asyncio
async def test_pharmacist_can_add_stock(
    api_client,
    db_session,
):
    hospital, pharmacist_user, medicine = (
        await create_stock_setup(
            db_session,
            role_id=7,
        )
    )

    medicine_id = medicine.id
    previous_override = override_user(pharmacist_user)

    try:
        response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine_id,
                "transaction_type": "IN",
                "quantity": 5,
                "reason": "Pharmacy delivery",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 200, response.text

        await db_session.refresh(medicine)

        assert medicine.quantity == 15

    finally:
        restore_user(previous_override)


# ============================================================
# TEST 4: INSUFFICIENT STOCK MUST BE REJECTED
# ============================================================

@pytest.mark.asyncio
async def test_stock_out_rejects_insufficient_quantity(
    api_client,
    db_session,
):
    hospital, admin, medicine = await create_stock_setup(
        db_session,
        role_id=2,
    )

    medicine_id = medicine.id
    previous_override = override_user(admin)

    try:
        response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine_id,
                "transaction_type": "OUT",
                "quantity": 100,
                "reason": "Excess issue attempt",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == "Insufficient stock"

        await db_session.refresh(medicine)

        assert medicine.quantity == 10

        result = await db_session.execute(
            select(func.count()).select_from(
                MedicineStockTransaction
            ).where(
                MedicineStockTransaction.medicine_id
                == medicine_id
            )
        )

        assert result.scalar_one() == 0

    finally:
        restore_user(previous_override)


# ============================================================
# TEST 5: OTHER HOSPITAL MEDICINE ACCESS MUST BE BLOCKED
# ============================================================

@pytest.mark.asyncio
async def test_admin_cannot_manage_other_hospital_medicine(
    api_client,
    db_session,
):
    hospital1, admin, medicine1 = await create_stock_setup(
        db_session,
        role_id=2,
    )

    hospital2 = Hospital(
        name="Other Stock Hospital",
        email="other_stock_hospital@example.com",
        phone="9000000102",
        address="Other Street",
        city="Ongole",
        state="Andhra Pradesh",
        country="India",
        pincode="523001",
    )

    db_session.add(hospital2)
    await db_session.flush()

    other_medicine = Medicine(
        hospital_id=hospital2.id,
        medicine_name="Other Hospital Medicine",
        unit="Tablets",
        quantity=15,
        reorder_level=5,
        is_active=True,
    )

    db_session.add(other_medicine)
    await db_session.flush()

    previous_override = override_user(admin)

    try:
        response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": other_medicine.id,
                "transaction_type": "OUT",
                "quantity": 2,
                "reason": "Unauthorized attempt",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 403

        await db_session.refresh(other_medicine)

        assert other_medicine.quantity == 15

    finally:
        restore_user(previous_override)


# ============================================================
# TEST 6: INVALID TRANSACTION TYPE MUST BE REJECTED
# ============================================================

@pytest.mark.asyncio
async def test_invalid_transaction_type_is_rejected(
    api_client,
    db_session,
):
    hospital, admin, medicine = await create_stock_setup(
        db_session,
        role_id=2,
    )

    previous_override = override_user(admin)

    try:
        response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine.id,
                "transaction_type": "TRANSFER",
                "quantity": 5,
                "reason": "Invalid transaction",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == (
            "Transaction type must be IN or OUT"
        )

        await db_session.refresh(medicine)

        assert medicine.quantity == 10

    finally:
        restore_user(previous_override)


# ============================================================
# TEST 7: FUTURE TRANSACTION DATE MUST BE REJECTED
# ============================================================

@pytest.mark.asyncio
async def test_future_transaction_date_is_rejected(
    api_client,
    db_session,
):
    hospital, admin, medicine = await create_stock_setup(
        db_session,
        role_id=2,
    )

    previous_override = override_user(admin)

    try:
        response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine.id,
                "transaction_type": "IN",
                "quantity": 5,
                "reason": "Future delivery",
                "transaction_date": (
                    date.today() + timedelta(days=1)
                ).isoformat(),
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == (
            "Transaction date cannot be in the future"
        )

        await db_session.refresh(medicine)

        assert medicine.quantity == 10

    finally:
        restore_user(previous_override)


# ============================================================
# TEST 8: PHARMACIST WITHOUT ACTIVE PROFILE IS BLOCKED
# ============================================================

@pytest.mark.asyncio
async def test_pharmacist_without_active_profile_is_blocked(
    api_client,
    db_session,
):
    hospital, pharmacist_user, medicine = (
        await create_stock_setup(
            db_session,
            role_id=7,
            pharmacist_active=False,
        )
    )

    previous_override = override_user(pharmacist_user)

    try:
        response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine.id,
                "transaction_type": "IN",
                "quantity": 5,
                "reason": "Test delivery",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 403
        assert response.json()["detail"] == (
            "Active Pharmacist profile not found"
        )

        await db_session.refresh(medicine)

        assert medicine.quantity == 10

    finally:
        restore_user(previous_override)


# ============================================================
# TEST 9: STOCK TRANSACTION HISTORY
# ============================================================

@pytest.mark.asyncio
async def test_stock_transaction_history(
    api_client,
    db_session,
):
    hospital, admin, medicine = await create_stock_setup(
        db_session,
        role_id=2,
    )

    medicine_id = medicine.id
    previous_override = override_user(admin)

    try:
        # Create first transaction
        response1 = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine_id,
                "transaction_type": "IN",
                "quantity": 10,
                "reason": "First delivery",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert response1.status_code == 200, response1.text

        # Create second transaction
        response2 = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine_id,
                "transaction_type": "OUT",
                "quantity": 3,
                "reason": "Medicine issued",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert response2.status_code == 200, response2.text

        # Fetch transaction history
        history_response = await api_client.get(
            f"/api/medicine-stock/{medicine_id}"
        )

        assert history_response.status_code == 200

        history = history_response.json()

        assert len(history) == 2

        # Newest transaction should appear first
        assert history[0]["transaction_type"] == "OUT"
        assert history[0]["quantity"] == 3

        assert history[1]["transaction_type"] == "IN"
        assert history[1]["quantity"] == 10

        await db_session.refresh(medicine)

        assert medicine.quantity == 17

    finally:
        restore_user(previous_override)
# ============================================================
# ADDITIONAL TEST 1: INACTIVE USER CANNOT MANAGE STOCK
# ============================================================

@pytest.mark.asyncio
async def test_inactive_user_cannot_manage_stock(
    api_client,
    db_session,
):
    hospital, admin, medicine = await create_stock_setup(
        db_session,
        role_id=2,
    )

    admin.is_active = False
    await db_session.flush()

    previous_override = override_user(admin)

    try:
        response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine.id,
                "transaction_type": "IN",
                "quantity": 5,
                "reason": "Test inactive user",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 403
        assert response.json()["detail"] == (
            "Inactive users cannot manage medicine stock"
        )

    finally:
        restore_user(previous_override)


# ============================================================
# ADDITIONAL TEST 2: WRONG ROLE CANNOT MANAGE STOCK
# ============================================================

@pytest.mark.asyncio
async def test_wrong_role_cannot_manage_stock(
    api_client,
    db_session,
):
    hospital, user, medicine = await create_stock_setup(
        db_session,
        role_id=3,
    )

    previous_override = override_user(user)

    try:
        response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine.id,
                "transaction_type": "IN",
                "quantity": 5,
                "reason": "Test wrong role",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 403
        assert response.json()["detail"] == (
            "Only Hospital Admin or Pharmacist can manage medicine stock"
        )

    finally:
        restore_user(previous_override)


# ============================================================
# ADDITIONAL TEST 3: NEGATIVE QUANTITY IS REJECTED
# ============================================================

@pytest.mark.asyncio
async def test_negative_stock_quantity_is_rejected(
    api_client,
    db_session,
):
    hospital, admin, medicine = await create_stock_setup(
        db_session,
        role_id=2,
    )

    previous_override = override_user(admin)

    try:
        response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine.id,
                "transaction_type": "IN",
                "quantity": -5,
                "reason": "Test negative quantity",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 422

    finally:
        restore_user(previous_override)
# ============================================================
# ADDITIONAL TEST 4: INACTIVE MEDICINE IS NOT FOUND
# ============================================================

@pytest.mark.asyncio
async def test_inactive_medicine_is_rejected(
    api_client,
    db_session,
):
    hospital, admin, medicine = await create_stock_setup(
        db_session,
        role_id=2,
    )

    medicine.is_active = False
    await db_session.flush()

    previous_override = override_user(admin)

    try:
        response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine.id,
                "transaction_type": "IN",
                "quantity": 5,
                "reason": "Inactive medicine test",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Medicine not found"

    finally:
        restore_user(previous_override)


# ============================================================
# ADDITIONAL TEST 5: CROSS-HOSPITAL HISTORY ACCESS BLOCKED
# ============================================================

@pytest.mark.asyncio
async def test_admin_cannot_view_other_hospital_stock_history(
    api_client,
    db_session,
):
    hospital1, admin, medicine1 = await create_stock_setup(
        db_session,
        role_id=2,
    )

    hospital2 = Hospital(
        name="Other Stock Hospital",
        email="other_stock@example.com",
        phone="9000000102",
        address="Other Street",
        city="Guntur",
        state="Andhra Pradesh",
        country="India",
        pincode="522002",
    )

    db_session.add(hospital2)
    await db_session.flush()

    other_medicine = Medicine(
        hospital_id=hospital2.id,
        medicine_name="Other Hospital Medicine",
        unit="Tablets",
        quantity=10,
        reorder_level=5,
        is_active=True,
    )

    db_session.add(other_medicine)
    await db_session.flush()

    previous_override = override_user(admin)

    try:
        response = await api_client.get(
            f"/api/medicine-stock/{other_medicine.id}"
        )

        assert response.status_code == 403
        assert response.json()["detail"] == (
            "You can only view stock history from your own hospital"
        )

    finally:
        restore_user(previous_override)


# ============================================================
# ADDITIONAL TEST 6: PHARMACIST CAN REDUCE STOCK
# ============================================================

@pytest.mark.asyncio
async def test_pharmacist_can_reduce_stock(
    api_client,
    db_session,
):
    hospital, pharmacist, medicine = await create_stock_setup(
        db_session,
        role_id=7,
    )

    previous_override = override_user(pharmacist)

    try:
        response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine.id,
                "transaction_type": "OUT",
                "quantity": 3,
                "reason": "Pharmacist issued medicine",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 200, response.text

        await db_session.refresh(medicine)

        assert medicine.quantity == 7
        assert response.json()["transaction_type"] == "OUT"

    finally:
        restore_user(previous_override)

# ============================================================
# LOW STOCK ALERT TESTS
# ============================================================

@pytest.mark.asyncio
async def test_low_stock_api_returns_medicines_at_or_below_reorder_level(
    api_client,
    db_session,
):
    hospital, admin, medicine = await create_stock_setup(
        db_session,
        role_id=2,
    )

    # Exactly equal to reorder level
    medicine.quantity = 5

    below_stock = Medicine(
        hospital_id=hospital.id,
        medicine_name="Low Stock Test Medicine",
        unit="Tablets",
        quantity=2,
        reorder_level=5,
        is_active=True,
    )

    normal_stock = Medicine(
        hospital_id=hospital.id,
        medicine_name="Normal Stock Test Medicine",
        unit="Tablets",
        quantity=10,
        reorder_level=5,
        is_active=True,
    )

    inactive_medicine = Medicine(
        hospital_id=hospital.id,
        medicine_name="Inactive Low Stock Medicine",
        unit="Tablets",
        quantity=1,
        reorder_level=5,
        is_active=False,
    )

    db_session.add_all([
        below_stock,
        normal_stock,
        inactive_medicine,
    ])
    await db_session.flush()

    previous_override = override_user(admin)

    try:
        response = await api_client.get(
            "/api/medicines/low-stock"
        )

        assert response.status_code == 200, response.text

        data = response.json()
        returned_ids = {item["id"] for item in data}

        assert medicine.id in returned_ids
        assert below_stock.id in returned_ids

        assert normal_stock.id not in returned_ids
        assert inactive_medicine.id not in returned_ids

    finally:
        restore_user(previous_override)


@pytest.mark.asyncio
async def test_low_stock_api_does_not_show_other_hospital_medicines(
    api_client,
    db_session,
):
    hospital, admin, medicine = await create_stock_setup(
        db_session,
        role_id=2,
    )

    medicine.quantity = 2

    other_hospital = Hospital(
        name="Other Low Stock Hospital",
        email="other_low_stock@example.com",
        phone="9000000199",
        address="Other Street",
        city="Ongole",
        state="Andhra Pradesh",
        country="India",
        pincode="523099",
    )

    db_session.add(other_hospital)
    await db_session.flush()

    other_medicine = Medicine(
        hospital_id=other_hospital.id,
        medicine_name="Other Hospital Low Stock Medicine",
        unit="Tablets",
        quantity=1,
        reorder_level=5,
        is_active=True,
    )

    db_session.add(other_medicine)
    await db_session.flush()

    previous_override = override_user(admin)

    try:
        response = await api_client.get(
            "/api/medicines/low-stock"
        )

        assert response.status_code == 200, response.text

        returned_ids = {
            item["id"] for item in response.json()
        }

        assert medicine.id in returned_ids
        assert other_medicine.id not in returned_ids

    finally:
        restore_user(previous_override)


@pytest.mark.asyncio
async def test_wrong_role_cannot_view_low_stock_medicines(
    api_client,
    db_session,
):
    hospital, user, medicine = await create_stock_setup(
        db_session,
        role_id=3,
    )

    previous_override = override_user(user)

    try:
        response = await api_client.get(
            "/api/medicines/low-stock"
        )

        assert response.status_code == 403

    finally:
        restore_user(previous_override)


@pytest.mark.asyncio
async def test_inactive_user_cannot_view_low_stock_medicines(
    api_client,
    db_session,
):
    hospital, admin, medicine = await create_stock_setup(
        db_session,
        role_id=2,
    )

    admin.is_active = False
    await db_session.flush()

    previous_override = override_user(admin)

    try:
        response = await api_client.get(
            "/api/medicines/low-stock"
        )

        assert response.status_code == 403

    finally:
        restore_user(previous_override)


@pytest.mark.asyncio
async def test_pharmacist_can_view_own_hospital_low_stock_medicines(
    api_client,
    db_session,
):
    hospital, pharmacist, medicine = await create_stock_setup(
        db_session,
        role_id=7,
    )

    medicine.quantity = 2
    await db_session.flush()

    previous_override = override_user(pharmacist)

    try:
        response = await api_client.get(
            "/api/medicines/low-stock"
        )

        assert response.status_code == 200, response.text

        returned_ids = {
            item["id"] for item in response.json()
        }

        assert medicine.id in returned_ids

    finally:
        restore_user(previous_override)

# ============================================================
# AUTOMATIC LOW STOCK NOTIFICATION TEST
# ============================================================

@pytest.mark.asyncio
async def test_stock_out_creates_low_stock_notifications(
    api_client,
    db_session,
):
    hospital, admin, medicine = await create_stock_setup(
        db_session,
        role_id=2,
    )

    # Create active pharmacist in the same hospital.
    pharmacist_role = Role(
        id=7,
        name="Pharmacist",
    )

    db_session.add(pharmacist_role)
    await db_session.flush()

    pharmacist_user = User(
        username="low_stock_pharmacist",
        email="low_stock_pharmacist@example.com",
        password="test_password",
        role_id=7,
        hospital_id=hospital.id,
        is_active=True,
    )

    db_session.add(pharmacist_user)
    await db_session.flush()

    pharmacist = Pharmacist(
        user_id=pharmacist_user.id,
        qualification="D.Pharm",
        experience_years=2,
        license_number="LOW-STOCK-LICENSE-001",
        is_active=True,
    )

    db_session.add(pharmacist)
    await db_session.flush()

    previous_override = override_user(admin)

    try:
        response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine.id,
                "transaction_type": "OUT",
                "quantity": 6,
                "reason": "Medicine issued",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert response.status_code == 200, response.text

        await db_session.refresh(medicine)

        assert medicine.quantity == 4

        result = await db_session.execute(
            select(Notification).where(
                Notification.medicine_id == medicine.id,
                Notification.hospital_id == hospital.id,
            )
        )

        notifications = result.scalars().all()

        assert len(notifications) == 2

        notified_user_ids = {
            notification.user_id
            for notification in notifications
        }

        assert notified_user_ids == {
            admin.id,
            pharmacist_user.id,
        }

        for notification in notifications:
            assert notification.is_read is False
            assert "Low Stock" in notification.title

    finally:
        restore_user(previous_override)

@pytest.mark.asyncio
async def test_stock_remaining_low_does_not_create_duplicate_notifications(
    api_client,
    db_session,
):
    hospital, admin, medicine = await create_stock_setup(
        db_session,
        role_id=2,
    )

    previous_override = override_user(admin)

    try:
        # First OUT: 10 -> 4, should create one notification.
        first_response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine.id,
                "transaction_type": "OUT",
                "quantity": 6,
                "reason": "Medicine issued",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert first_response.status_code == 200, first_response.text

        # Second OUT: 4 -> 3, should not create another notification.
        second_response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine.id,
                "transaction_type": "OUT",
                "quantity": 1,
                "reason": "Medicine issued again",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert second_response.status_code == 200, second_response.text

        result = await db_session.execute(
            select(Notification).where(
                Notification.medicine_id == medicine.id,
                Notification.hospital_id == hospital.id,
            )
        )

        notifications = result.scalars().all()

        assert len(notifications) == 1

    finally:
        restore_user(previous_override)

@pytest.mark.asyncio
async def test_replenishment_then_stock_out_creates_new_notification(
    api_client,
    db_session,
):
    hospital, admin, medicine = await create_stock_setup(
        db_session,
        role_id=2,
    )

    previous_override = override_user(admin)

    try:
        # First OUT: 10 -> 4. First notification.
        first_response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine.id,
                "transaction_type": "OUT",
                "quantity": 6,
                "reason": "First stock issue",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert first_response.status_code == 200, first_response.text

        # IN: 4 -> 10. Stock replenished above reorder level.
        in_response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine.id,
                "transaction_type": "IN",
                "quantity": 6,
                "reason": "Stock replenishment",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert in_response.status_code == 200, in_response.text

        # Second OUT: 10 -> 4. New notification expected.
        second_response = await api_client.post(
            "/api/medicine-stock/transaction",
            json={
                "medicine_id": medicine.id,
                "transaction_type": "OUT",
                "quantity": 6,
                "reason": "Second stock issue",
                "transaction_date": date.today().isoformat(),
            },
        )

        assert second_response.status_code == 200, second_response.text

        result = await db_session.execute(
            select(Notification).where(
                Notification.medicine_id == medicine.id,
                Notification.hospital_id == hospital.id,
            )
        )

        notifications = result.scalars().all()

        assert len(notifications) == 2

    finally:
        restore_user(previous_override)
