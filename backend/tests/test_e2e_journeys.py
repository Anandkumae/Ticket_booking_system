import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import Booking, BookingStatus, Event, User, UserRole
from app.services.auth_service import bootstrap_admin


def test_e2e_scenario_1_register_login_view_book_my_bookings(
    client: TestClient, db_session: Session
) -> None:
    """Scenario 1: Register -> Login -> View Events -> Book Tickets -> View My Bookings."""
    bootstrap_admin(
        db=db_session,
        name="E2E Admin",
        email="e2eadmin1@example.com",
        password="AdminPassword123!",
    )
    admin_login = client.post(
        "/api/auth/login",
        json={"email": "e2eadmin1@example.com", "password": "AdminPassword123!"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    event_dt = (datetime.now(UTC) + timedelta(days=12)).isoformat()
    created_event = client.post(
        "/api/events",
        json={
            "event_code": "E2E-SCEN-1",
            "name": "Symphony Under Stars",
            "venue": "City Amphitheater",
            "category": "Music",
            "event_datetime": event_dt,
            "ticket_price": "65.00",
            "available_seats": 20,
        },
        headers=admin_headers,
    )
    assert created_event.status_code == 201
    event_id = created_event.json()["id"]

    # 1. Register
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Journey User",
            "email": "journey1@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201

    # 2. Login
    login = client.post(
        "/api/auth/login",
        json={"email": "journey1@example.com", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    user_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # 3. View Events (list & detail)
    events_list = client.get("/api/events")
    assert events_list.status_code == 200
    assert any(item["id"] == event_id for item in events_list.json()["items"])

    detail = client.get(f"/api/events/{event_id}")
    assert detail.status_code == 200
    assert detail.json()["available_seats"] == 20

    # 4. Book Tickets
    booking = client.post(
        f"/api/events/{event_id}/book",
        json={"tickets": 3},
        headers=user_headers,
    )
    assert booking.status_code == 201
    assert Decimal(str(booking.json()["total_price"])) == Decimal("195.00")

    # 5. View My Bookings
    my_bookings = client.get("/api/bookings/my", headers=user_headers)
    assert my_bookings.status_code == 200
    items = my_bookings.json()["items"]
    assert len(items) == 1
    assert items[0]["tickets"] == 3
    assert items[0]["status"] == BookingStatus.CONFIRMED.value
    assert items[0]["event"]["event_code"] == "E2E-SCEN-1"


def test_e2e_scenario_2_admin_create_update_add_seats(
    client: TestClient, db_session: Session
) -> None:
    """Scenario 2: Admin Login -> Create Event -> Update Event -> Add Seats."""
    bootstrap_admin(
        db=db_session,
        name="E2E Admin 2",
        email="e2eadmin2@example.com",
        password="AdminPassword123!",
    )
    login = client.post(
        "/api/auth/login",
        json={"email": "e2eadmin2@example.com", "password": "AdminPassword123!"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    event_dt = (datetime.now(UTC) + timedelta(days=14)).isoformat()
    created = client.post(
        "/api/events",
        json={
            "event_code": "E2E-SCEN-2",
            "name": "Tech Expo",
            "venue": "Hall B",
            "category": "Conference",
            "event_datetime": event_dt,
            "ticket_price": "100.00",
            "available_seats": 40,
        },
        headers=headers,
    )
    assert created.status_code == 201
    event_id = created.json()["id"]

    updated = client.put(
        f"/api/events/{event_id}",
        json={
            "event_code": "E2E-SCEN-2",
            "name": "Tech Expo Global",
            "venue": "Hall A",
            "category": "Conference",
            "event_datetime": event_dt,
            "ticket_price": "120.00",
            "available_seats": 40,
        },
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Tech Expo Global"
    assert updated.json()["venue"] == "Hall A"

    added = client.post(
        f"/api/events/{event_id}/add-seats",
        json={"seats": 25},
        headers=headers,
    )
    assert added.status_code == 200
    assert added.json()["available_seats"] == 65

    fetched = client.get(f"/api/events/{event_id}")
    assert fetched.status_code == 200
    assert fetched.json()["available_seats"] == 65


def test_e2e_scenario_3_book_cancel_verify_restored_seats(
    client: TestClient, db_session: Session
) -> None:
    """Scenario 3: User Login -> Book Tickets -> Cancel Booking -> Verify Restored Seats."""
    bootstrap_admin(
        db=db_session,
        name="E2E Admin 3",
        email="e2eadmin3@example.com",
        password="AdminPassword123!",
    )
    admin_login = client.post(
        "/api/auth/login",
        json={"email": "e2eadmin3@example.com", "password": "AdminPassword123!"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    event_resp = client.post(
        "/api/events",
        json={
            "event_code": "E2E-SCEN-3",
            "name": "Indie Fest",
            "venue": "Park Stage",
            "category": "Music",
            "event_datetime": (datetime.now(UTC) + timedelta(days=9)).isoformat(),
            "ticket_price": "35.00",
            "available_seats": 15,
        },
        headers=admin_headers,
    )
    event_id = event_resp.json()["id"]

    client.post(
        "/api/auth/register",
        json={
            "name": "Canceller",
            "email": "e2ecancel@example.com",
            "password": "StrongPassword123!",
        },
    )
    login = client.post(
        "/api/auth/login",
        json={"email": "e2ecancel@example.com", "password": "StrongPassword123!"},
    )
    user_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    booking = client.post(
        f"/api/events/{event_id}/book",
        json={"tickets": 5},
        headers=user_headers,
    )
    assert booking.status_code == 201
    booking_id = booking.json()["id"]
    assert client.get(f"/api/events/{event_id}").json()["available_seats"] == 10

    cancelled = client.post(
        f"/api/bookings/{booking_id}/cancel",
        headers=user_headers,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == BookingStatus.CANCELLED.value

    assert client.get(f"/api/events/{event_id}").json()["available_seats"] == 15
    my_bookings = client.get("/api/bookings/my", headers=user_headers).json()["items"]
    assert my_bookings[0]["status"] == BookingStatus.CANCELLED.value


def test_e2e_scenario_4_user_a_cannot_cancel_user_b_booking(
    client: TestClient, db_session: Session
) -> None:
    """Scenario 4: User A attempts to cancel User B's booking and is rejected."""
    bootstrap_admin(
        db=db_session,
        name="E2E Admin 4",
        email="e2eadmin4@example.com",
        password="AdminPassword123!",
    )
    admin_login = client.post(
        "/api/auth/login",
        json={"email": "e2eadmin4@example.com", "password": "AdminPassword123!"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    event_resp = client.post(
        "/api/events",
        json={
            "event_code": "E2E-SCEN-4",
            "name": "Comedy Night",
            "venue": "Downtown Club",
            "category": "Comedy",
            "event_datetime": (datetime.now(UTC) + timedelta(days=5)).isoformat(),
            "ticket_price": "25.00",
            "available_seats": 10,
        },
        headers=admin_headers,
    )
    event_id = event_resp.json()["id"]

    for email in ("usera@example.com", "userb@example.com"):
        assert (
            client.post(
                "/api/auth/register",
                json={
                    "name": email.split("@")[0],
                    "email": email,
                    "password": "StrongPassword123!",
                },
            ).status_code
            == 201
        )

    token_a = client.post(
        "/api/auth/login",
        json={"email": "usera@example.com", "password": "StrongPassword123!"},
    ).json()["access_token"]
    token_b = client.post(
        "/api/auth/login",
        json={"email": "userb@example.com", "password": "StrongPassword123!"},
    ).json()["access_token"]

    booking_b = client.post(
        f"/api/events/{event_id}/book",
        json={"tickets": 2},
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert booking_b.status_code == 201
    booking_b_id = booking_b.json()["id"]

    forbidden = client.post(
        f"/api/bookings/{booking_b_id}/cancel",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert forbidden.status_code == 403
    assert client.get(f"/api/events/{event_id}").json()["available_seats"] == 8


def test_e2e_scenario_5_two_users_simultaneous_remaining_inventory(
    test_engine: Engine,
) -> None:
    """Scenario 5: Two users simultaneously request 2 out of 3 remaining seats."""
    with Session(bind=test_engine) as setup_db:
        user_1 = User(
            name="E2E Concurrent 1",
            email="e2econc1@example.com",
            password_hash=hash_password("StrongPassword123!"),
            role=UserRole.USER.value,
        )
        user_2 = User(
            name="E2E Concurrent 2",
            email="e2econc2@example.com",
            password_hash=hash_password("StrongPassword123!"),
            role=UserRole.USER.value,
        )
        event = Event(
            event_code="E2E-SCEN-5",
            name="Championship Finals",
            venue="National Stadium",
            category="Sports",
            event_datetime=datetime.now(UTC) + timedelta(days=8),
            ticket_price=Decimal("80.00"),
            available_seats=3,
        )
        setup_db.add_all([user_1, user_2, event])
        setup_db.commit()
        user_ids = [user_1.id, user_2.id]
        event_id = event.id

    def _override_real_db():
        with Session(bind=test_engine) as req_db:
            yield req_db

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_real_db

    try:
        tokens = [
            create_access_token(str(uid), {"role": UserRole.USER.value})
            for uid in user_ids
        ]
        barrier = threading.Barrier(2)

        def _book(token: str) -> int:
            with TestClient(app) as local_client:
                barrier.wait(timeout=5)
                resp = local_client.post(
                    f"/api/events/{event_id}/book",
                    json={"tickets": 2},
                    headers={"Authorization": f"Bearer {token}"},
                )
                return resp.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(_book, tokens))

        assert sorted(statuses) == [201, 409]

        with Session(bind=test_engine) as verify_db:
            persisted_event = verify_db.scalar(select(Event).where(Event.id == event_id))
            bookings = list(
                verify_db.scalars(select(Booking).where(Booking.event_id == event_id)).all()
            )
            assert persisted_event is not None
            assert persisted_event.available_seats == 1
            assert len(bookings) == 1
            assert bookings[0].tickets == 2
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

        with Session(bind=test_engine) as cleanup_db:
            cleanup_db.query(Booking).filter(Booking.event_id == event_id).delete()
            cleanup_db.query(Event).filter(Event.id == event_id).delete()
            cleanup_db.query(User).filter(User.id.in_(user_ids)).delete()
            cleanup_db.commit()
