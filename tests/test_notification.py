
import pytest

from app.main import app
from app.core.auth import get_current_user

from app.models.user import User
from app.models.hospital import Hospital
from app.models.role import Role
from app.models.medicine import Medicine
from app.models.notification import Notification


@pytest.mark.asyncio
async def test_hospital_admin_can_view_and_read_notifications(
    api_client, db_session
):
    hospital = Hospital(
    name="Test Hospital",
    email="patient-test-hospital@example.com",
    phone="9876543210",
    address="Test Street",
    city="Guntur",
    state="Andhra Pradesh",
    country="India",
    pincode="522001"
)
    role = Role(id=2, name="Hospital Admin")

    db_session.add_all([hospital, role])
    await db_session.flush()

    admin = User(
        username="notification_admin",
        email="notification_admin@example.com",
        password="test_password",
        role_id=2,
        hospital_id=hospital.id,
        is_active=True,
    )

    medicine = Medicine(
        hospital_id=hospital.id,
        medicine_name="Notification Paracetamol",
        unit="Tablets",
        quantity=3,
        reorder_level=10,
        is_active=True,
    )

    db_session.add_all([admin, medicine])
    await db_session.flush()

    notification = Notification(
        user_id=admin.id,
        hospital_id=hospital.id,
        medicine_id=medicine.id,
        title="Low Stock Alert",
        message="Paracetamol stock is below reorder level.",
        is_read=False,
    )

    db_session.add(notification)
    await db_session.flush()

    notification_id = notification.id

    previous_override = app.dependency_overrides.get(
        get_current_user
    )

    async def override_current_user():
        return admin

    app.dependency_overrides[get_current_user] = (
        override_current_user
    )

    try:
        # Get notifications
        response = await api_client.get(
            "/api/notifications/"
        )

        assert response.status_code == 200, response.text

        data = response.json()

        assert len(data) == 1
        assert data[0]["id"] == notification_id
        assert data[0]["title"] == "Low Stock Alert"
        assert data[0]["is_read"] is False

        # Get unread count
        response = await api_client.get(
            "/api/notifications/unread-count"
        )

        assert response.status_code == 200, response.text
        assert response.json()["unread_count"] == 1

        # Mark notification as read
        response = await api_client.patch(
            f"/api/notifications/{notification_id}/read"
        )

        assert response.status_code == 200, response.text
        assert response.json()["is_read"] is True

        # Verify unread count becomes zero
        response = await api_client.get(
            "/api/notifications/unread-count"
        )

        assert response.status_code == 200, response.text
        assert response.json()["unread_count"] == 0

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(
                get_current_user, None
            )
        else:
            app.dependency_overrides[get_current_user] = (
                previous_override
            )

@pytest.mark.asyncio
async def test_hospital_admin_cannot_view_other_hospital_notifications(
    api_client, db_session
):
    hospital1 = Hospital(
        name="Hospital One",
        email="hospital_one_notification@example.com",
        phone="9000000092",
        address="Street One",
        city="Guntur",
        state="Andhra Pradesh",
        country="India",
        pincode="522001",
    )

    hospital2 = Hospital(
        name="Hospital Two",
        email="hospital_two_notification@example.com",
        phone="9000000093",
        address="Street Two",
        city="Guntur",
        state="Andhra Pradesh",
        country="India",
        pincode="522002",
    )

    role = Role(id=2, name="Hospital Admin")

    db_session.add_all([hospital1, hospital2, role])
    await db_session.flush()

    admin = User(
        username="hospital_one_admin",
        email="hospital_one_admin@example.com",
        password="test_password",
        role_id=2,
        hospital_id=hospital1.id,
        is_active=True,
    )

    medicine = Medicine(
        hospital_id=hospital2.id,
        medicine_name="Other Hospital Medicine",
        unit="Tablets",
        quantity=2,
        reorder_level=10,
        is_active=True,
    )

    db_session.add_all([admin, medicine])
    await db_session.flush()

    notification = Notification(
        user_id=admin.id,
        hospital_id=hospital2.id,
        medicine_id=medicine.id,
        title="Other Hospital Alert",
        message="This belongs to another hospital.",
        is_read=False,
    )

    db_session.add(notification)
    await db_session.flush()

    notification_id = notification.id

    previous_override = app.dependency_overrides.get(
        get_current_user
    )

    async def override_current_user():
        return admin

    app.dependency_overrides[get_current_user] = (
        override_current_user
    )

    try:
        response = await api_client.get(
            "/api/notifications/"
        )

        assert response.status_code == 200
        assert response.json() == []

        response = await api_client.patch(
            f"/api/notifications/{notification_id}/read"
        )

        assert response.status_code == 404

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(
                get_current_user, None
            )
        else:
            app.dependency_overrides[get_current_user] = (
                previous_override
            )

from app.models.pharmacist import Pharmacist


@pytest.mark.asyncio
async def test_active_pharmacist_can_view_notifications(
    api_client, db_session
):
    hospital = Hospital(
        name="Pharmacist Notification Hospital",
        email="pharmacist_notification@example.com",
        phone="9000000094",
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
        username="notification_pharmacist",
        email="notification_pharmacist@example.com",
        password="test_password",
        role_id=7,
        hospital_id=hospital.id,
        is_active=True,
    )

    medicine = Medicine(
        hospital_id=hospital.id,
        medicine_name="Pharmacist Test Medicine",
        unit="Tablets",
        quantity=2,
        reorder_level=10,
        is_active=True,
    )

    db_session.add_all([pharmacist_user, medicine])
    await db_session.flush()

    pharmacist = Pharmacist(
        user_id=pharmacist_user.id,
        is_active=True,
    )

    notification = Notification(
        user_id=pharmacist_user.id,
        hospital_id=hospital.id,
        medicine_id=medicine.id,
        title="Low Stock Alert",
        message="Medicine stock is low.",
        is_read=False,
    )

    db_session.add_all([pharmacist, notification])
    await db_session.flush()

    previous_override = app.dependency_overrides.get(
        get_current_user
    )

    async def override_current_user():
        return pharmacist_user

    app.dependency_overrides[get_current_user] = (
        override_current_user
    )

    try:
        response = await api_client.get(
            "/api/notifications/"
        )

        assert response.status_code == 200, response.text
        assert len(response.json()) == 1
        assert response.json()[0]["title"] == "Low Stock Alert"

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(
                get_current_user, None
            )
        else:
            app.dependency_overrides[get_current_user] = (
                previous_override
            )

@pytest.mark.asyncio
async def test_inactive_pharmacist_cannot_view_notifications(
    api_client, db_session
):
    hospital = Hospital(
        name="Inactive Pharmacist Hospital",
        email="inactive_pharmacist@example.com",
        phone="9000000095",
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
        username="inactive_notification_pharmacist",
        email="inactive_notification_pharmacist@example.com",
        password="test_password",
        role_id=7,
        hospital_id=hospital.id,
        is_active=True,
    )

    db_session.add(pharmacist_user)
    await db_session.flush()

    pharmacist = Pharmacist(
        user_id=pharmacist_user.id,
        is_active=False,
    )

    db_session.add(pharmacist)
    await db_session.flush()

    previous_override = app.dependency_overrides.get(
        get_current_user
    )

    async def override_current_user():
        return pharmacist_user

    app.dependency_overrides[get_current_user] = (
        override_current_user
    )

    try:
        response = await api_client.get(
            "/api/notifications/"
        )

        assert response.status_code == 403

        assert response.json()["detail"] == (
            "Active Pharmacist profile not found"
        )

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(
                get_current_user, None
            )
        else:
            app.dependency_overrides[get_current_user] = (
                previous_override
            )

@pytest.mark.asyncio
async def test_inactive_hospital_admin_cannot_view_notifications(
    api_client, db_session
):
    hospital = Hospital(
        name="Inactive Admin Hospital",
        email="inactive_admin_hospital@example.com",
        phone="9000000096",
        address="Test Street",
        city="Guntur",
        state="Andhra Pradesh",
        country="India",
        pincode="522005",
    )

    role = Role(id=2, name="Hospital Admin")

    db_session.add_all([hospital, role])
    await db_session.flush()

    admin = User(
        username="inactive_notification_admin",
        email="inactive_notification_admin@example.com",
        password="test_password",
        role_id=2,
        hospital_id=hospital.id,
        is_active=False,
    )

    db_session.add(admin)
    await db_session.flush()

    previous_override = app.dependency_overrides.get(
        get_current_user
    )

    async def override_current_user():
        return admin

    app.dependency_overrides[get_current_user] = (
        override_current_user
    )

    try:
        response = await api_client.get(
            "/api/notifications/"
        )

        assert response.status_code == 403

        assert response.json()["detail"] == (
            "Inactive users cannot access notifications"
        )

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(
                get_current_user, None
            )
        else:
            app.dependency_overrides[get_current_user] = (
                previous_override
            )
@pytest.mark.asyncio
async def test_patient_cannot_view_notifications(api_client, db_session):
    hospital = Hospital(
    name="Patient Test Hospital",
    email="patient-test-hospital@example.com",
    phone="9876543210",
    address="Test Street",
    city="Guntur",
    state="Andhra Pradesh",
    country="India",
    pincode="522001",
)


    db_session.add(hospital)
    await db_session.flush()

    role = Role(id=8, name="Patient")
    db_session.add(role)
    await db_session.flush()

    patient = User(
        username="notification_patient",
        email="notification_patient@test.com",
        password="testpassword",
        role_id=8,
        hospital_id=hospital.id,
        is_active=True,
    )
    db_session.add(patient)
    await db_session.commit()

    previous_override = app.dependency_overrides.get(get_current_user)

    app.dependency_overrides[get_current_user] = lambda: patient

    try:
        response = await api_client.get("/api/notifications/")

        assert response.status_code == 403
        assert response.json()["detail"] == (
            "Only Hospital Admin or Pharmacist can access notifications"
        )

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_override