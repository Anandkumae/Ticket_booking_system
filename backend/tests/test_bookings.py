import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import Booking, BookingStatus, Event, User, UserRole
from app.services.auth_service import bootstrap_admin


def _auth_headers(client: TestClient, *, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _create_user_and_headers(
    client: TestClient,
    *,
    email: str = "buyer@example.com",
    password: str = "BuyerPass123!",
) -> dict[str, str]:
    reg = client.post(
        "/api/auth/register",
        json={"name": "Ticket Buyer", "email": email, "password": password},
    )
    assert reg.status_code == 201
    return _auth_headers(client, email=email, password=password)


def _create_event_via_api(
    client: TestClient,
    db_session: Session,
    *,
    event_code: str = "BOOK-EVT-1",
    ticket_price: str = "49.99",
    available_seats: int = 10,
    days_ahead: int = 7,
) -> dict:
    bootstrap_admin(
        db=db_session,
        name="Booking Admin",
        email="bookingadmin@example.com",
        password="AdminPassword123!",
    )
    admin_headers = _auth_headers(
        client, email="bookingadmin@example.com", password="AdminPassword123!"
    )
    dt = (datetime.now(UTC) + timedelta(days=days_ahead)).isoformat()
    resp = client.post(
        "/api/events",
        json={
            "event_code": event_code,
            "name": "Live Show",
            "venue": "Main Arena",
            "category": "Music",
            "event_datetime": dt,
            "ticket_price": ticket_price,
            "available_seats": available_seats,
        },
        headers=admin_headers,
    )
    assert resp.status_code == 201
    return resp.json()


# --- Unit tests for booking schema validation ---


def test_booking_request_validation_unit() -> None:
    """BookingRequest accepts positive integers and rejects non-int, zero, or negative values."""
    from pydantic import ValidationError

    from app.schemas.booking import BookingCreateRequest

    valid = BookingCreateRequest(tickets=3)
    assert valid.tickets == 3

    for bad_value in [0, -1, 1.5, 2.0, True, "2", None]:
        with pytest.raises(ValidationError):
            BookingCreateRequest(tickets=bad_value)  # type: ignore[arg-type]


# --- Integration tests ---


def test_successful_booking_and_seat_calculation(
    client: TestClient, db_session: Session
) -> None:
    """Authenticated user books tickets, total_price is calculated, seats decrease."""
    event = _create_event_via_api(
        client, db_session, ticket_price="49.99", available_seats=10
    )
    user_headers = _create_user_and_headers(client)

    resp = client.post(
        f"/api/events/{event['id']}/book",
        json={"tickets": 3},
        headers=user_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["event_id"] == event["id"]
    assert data["tickets"] == 3
    assert Decimal(str(data["total_price"])) == Decimal("149.97")
    assert data["status"] == BookingStatus.CONFIRMED.value
    assert "booked_at" in data

    db_event = db_session.scalar(select(Event).where(Event.id == uuid.UUID(event["id"])))
    assert db_event is not None
    assert db_event.available_seats == 7


def test_booking_price_snapshot_unaffected_by_later_event_update(
    client: TestClient, db_session: Session
) -> None:
    """Confirmed booking keeps its booking-time total_price if event price later changes."""
    event = _create_event_via_api(
        client, db_session, event_code="PRICE-SNAP", ticket_price="30.00", available_seats=10
    )
    user_headers = _create_user_and_headers(client, email="snap@example.com")

    book_resp = client.post(
        f"/api/events/{event['id']}/book",
        json={"tickets": 2},
        headers=user_headers,
    )
    assert book_resp.status_code == 201
    booking_id = uuid.UUID(book_resp.json()["id"])
    assert Decimal(str(book_resp.json()["total_price"])) == Decimal("60.00")

    admin_headers = _auth_headers(
        client, email="bookingadmin@example.com", password="AdminPassword123!"
    )
    update_resp = client.put(
        f"/api/events/{event['id']}",
        json={
            "event_code": "PRICE-SNAP",
            "name": "Live Show",
            "venue": "Main Arena",
            "category": "Music",
            "event_datetime": event["event_datetime"],
            "ticket_price": "99.00",
            "available_seats": 8,
        },
        headers=admin_headers,
    )
    assert update_resp.status_code == 200

    booking = db_session.scalar(select(Booking).where(Booking.id == booking_id))
    assert booking is not None
    assert booking.total_price == Decimal("60.00")


def test_insufficient_inventory_leaves_seats_unchanged(
    client: TestClient, db_session: Session
) -> None:
    """Requesting more tickets than available returns 409 and leaves seats untouched."""
    event = _create_event_via_api(
        client, db_session, event_code="LOW-SEATS", available_seats=3
    )
    user_headers = _create_user_and_headers(client)

    resp = client.post(
        f"/api/events/{event['id']}/book",
        json={"tickets": 4},
        headers=user_headers,
    )
    assert resp.status_code == 409

    db_event = db_session.scalar(select(Event).where(Event.id == uuid.UUID(event["id"])))
    assert db_event is not None
    assert db_event.available_seats == 3
    assert db_session.scalar(select(func.count()).select_from(Booking)) == 0


@pytest.mark.parametrize("bad_tickets", [0, -2, 1.5, 2.0])
def test_invalid_ticket_quantities_rejected(
    client: TestClient, db_session: Session, bad_tickets: int | float
) -> None:
    """Zero, negative, and decimal ticket quantities return 422 without changing inventory."""
    event = _create_event_via_api(
        client, db_session, event_code=f"BAD-QTY-{bad_tickets}", available_seats=10
    )
    user_headers = _create_user_and_headers(client, email=f"qty{bad_tickets}@example.com")

    resp = client.post(
        f"/api/events/{event['id']}/book",
        json={"tickets": bad_tickets},
        headers=user_headers,
    )
    assert resp.status_code == 422

    db_event = db_session.scalar(select(Event).where(Event.id == uuid.UUID(event["id"])))
    assert db_event is not None
    assert db_event.available_seats == 10


def test_past_event_cannot_be_booked(client: TestClient, db_session: Session) -> None:
    """Events that have already started or passed return 400 and keep seats unchanged."""
    past_event = Event(
        event_code="PAST-BOOK",
        name="Past Show",
        venue="Old Hall",
        category="Music",
        event_datetime=datetime.now(UTC) - timedelta(minutes=1),
        ticket_price=Decimal("25.00"),
        available_seats=10,
    )
    db_session.add(past_event)
    db_session.commit()

    user_headers = _create_user_and_headers(client, email="late@example.com")
    resp = client.post(
        f"/api/events/{past_event.id}/book",
        json={"tickets": 1},
        headers=user_headers,
    )
    assert resp.status_code == 400

    db_session.refresh(past_event)
    assert past_event.available_seats == 10


def test_nonexistent_event_booking_returns_404(client: TestClient) -> None:
    """Booking a nonexistent event UUID returns 404 Not Found."""
    user_headers = _create_user_and_headers(client)
    resp = client.post(
        f"/api/events/{uuid.uuid4()}/book",
        json={"tickets": 1},
        headers=user_headers,
    )
    assert resp.status_code == 404


def test_unauthenticated_user_cannot_book(
    client: TestClient, db_session: Session
) -> None:
    """Unauthenticated booking request returns 401 Unauthorized."""
    event = _create_event_via_api(client, db_session, event_code="UNAUTH-BOOK")
    resp = client.post(f"/api/events/{event['id']}/book", json={"tickets": 1})
    assert resp.status_code == 401


def test_list_my_bookings_returns_only_current_users_bookings(
    client: TestClient, db_session: Session
) -> None:
    """GET /api/bookings/my returns paginated bookings with event info for caller only."""
    unauth = client.get("/api/bookings/my")
    assert unauth.status_code == 401

    event = _create_event_via_api(
        client, db_session, event_code="MY-BOOK-EVT", available_seats=10
    )
    user_a_headers = _create_user_and_headers(client, email="mya@example.com")
    user_b_headers = _create_user_and_headers(client, email="myb@example.com")

    assert (
        client.post(
            f"/api/events/{event['id']}/book",
            json={"tickets": 2},
            headers=user_a_headers,
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/events/{event['id']}/book",
            json={"tickets": 1},
            headers=user_b_headers,
        ).status_code
        == 201
    )

    my_resp = client.get("/api/bookings/my", headers=user_a_headers)
    assert my_resp.status_code == 200
    body = my_resp.json()
    assert body["total"] == 1
    assert len(body["items"]) == 1
    assert body["items"][0]["tickets"] == 2
    assert body["items"][0]["event"]["event_code"] == "MY-BOOK-EVT"


def test_failed_transaction_rolls_back_inventory_change(
    test_engine: Engine,
) -> None:
    """If an error occurs after inventory decrement before commit, rollback restores seats."""
    from app.repositories.booking_repository import BookingRepository
    from app.services.booking_service import BookingService

    with Session(bind=test_engine) as setup_db:
        user = User(
            name="Rollback User",
            email="rollback@example.com",
            password_hash=hash_password("StrongPass123!"),
            role=UserRole.USER.value,
        )
        event = Event(
            event_code="ROLLBACK-EVT",
            name="Rollback Concert",
            venue="Test Arena",
            category="Music",
            event_datetime=datetime.now(UTC) + timedelta(days=5),
            ticket_price=Decimal("40.00"),
            available_seats=8,
        )
        setup_db.add_all([user, event])
        setup_db.commit()
        user_id = user.id
        event_id = event.id

    try:
        with Session(bind=test_engine) as tx_db:
            repo = BookingRepository(tx_db)

            def _explode_on_insert(*args, **kwargs):
                raise RuntimeError("Simulated DB crash before booking insert")

            repo.insert_booking = _explode_on_insert  # type: ignore[method-assign]
            service = BookingService(repo)
            with pytest.raises(RuntimeError, match="Simulated DB crash"):
                service.book_tickets(user_id=user_id, event_id=event_id, tickets=3)

        with Session(bind=test_engine) as verify_db:
            persisted_event = verify_db.scalar(select(Event).where(Event.id == event_id))
            booking_count = verify_db.scalar(
                select(func.count()).select_from(Booking).where(Booking.event_id == event_id)
            )
            assert persisted_event is not None
            assert persisted_event.available_seats == 8
            assert booking_count == 0
    finally:
        with Session(bind=test_engine) as cleanup_db:
            cleanup_db.query(Booking).filter(Booking.event_id == event_id).delete()
            cleanup_db.query(Event).filter(Event.id == event_id).delete()
            cleanup_db.query(User).filter(User.id == user_id).delete()
            cleanup_db.commit()


# --- Real PostgreSQL Concurrency Integration Tests ---


def test_concurrent_requests_for_last_seats_only_one_succeeds(
    test_engine: Engine,
) -> None:
    """Two simultaneous requests for 4 out of 5 seats: exactly one succeeds, one gets 409."""
    with Session(bind=test_engine) as setup_db:
        user_a = User(
            name="Concurrent A",
            email="conca@example.com",
            password_hash=hash_password("StrongPass123!"),
            role=UserRole.USER.value,
        )
        user_b = User(
            name="Concurrent B",
            email="concb@example.com",
            password_hash=hash_password("StrongPass123!"),
            role=UserRole.USER.value,
        )
        event = Event(
            event_code="CONC-5-4",
            name="Hot Show",
            venue="Intimate Club",
            category="Music",
            event_datetime=datetime.now(UTC) + timedelta(days=10),
            ticket_price=Decimal("55.00"),
            available_seats=5,
        )
        setup_db.add_all([user_a, user_b, event])
        setup_db.commit()
        user_a_id, user_b_id, event_id = user_a.id, user_b.id, event.id

    def _override_real_db():
        with Session(bind=test_engine) as req_db:
            yield req_db

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_real_db

    try:
        token_a = create_access_token(str(user_a_id), {"role": UserRole.USER.value})
        token_b = create_access_token(str(user_b_id), {"role": UserRole.USER.value})
        barrier = threading.Barrier(2)

        def _book(token: str) -> int:
            with TestClient(app) as local_client:
                barrier.wait(timeout=5)
                resp = local_client.post(
                    f"/api/events/{event_id}/book",
                    json={"tickets": 4},
                    headers={"Authorization": f"Bearer {token}"},
                )
                return resp.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(_book, [token_a, token_b]))

        assert sorted(statuses) == [201, 409]

        with Session(bind=test_engine) as verify_db:
            persisted_event = verify_db.scalar(select(Event).where(Event.id == event_id))
            bookings = list(
                verify_db.scalars(select(Booking).where(Booking.event_id == event_id)).all()
            )
            assert persisted_event is not None
            assert persisted_event.available_seats == 1
            assert len(bookings) == 1
            assert bookings[0].tickets == 4
            assert bookings[0].total_price == Decimal("220.00")
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

        with Session(bind=test_engine) as cleanup_db:
            cleanup_db.query(Booking).filter(Booking.event_id == event_id).delete()
            cleanup_db.query(Event).filter(Event.id == event_id).delete()
            cleanup_db.query(User).filter(User.id.in_([user_a_id, user_b_id])).delete()
            cleanup_db.commit()


def test_high_contention_ten_users_five_seats(test_engine: Engine) -> None:
    """10 simultaneous requests for 1 ticket each against 5 seats: 5 succeed, 5 get 409."""
    user_ids: list[uuid.UUID] = []
    with Session(bind=test_engine) as setup_db:
        users = [
            User(
                name=f"Burst User {i}",
                email=f"burst{i}@example.com",
                password_hash=hash_password("StrongPass123!"),
                role=UserRole.USER.value,
            )
            for i in range(10)
        ]
        event = Event(
            event_code="BURST-10-5",
            name="Flash Sale Show",
            venue="Small Stage",
            category="Music",
            event_datetime=datetime.now(UTC) + timedelta(days=10),
            ticket_price=Decimal("20.00"),
            available_seats=5,
        )
        setup_db.add_all([*users, event])
        setup_db.commit()
        user_ids = [u.id for u in users]
        event_id = event.id

    def _override_real_db():
        with Session(bind=test_engine) as req_db:
            yield req_db

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_real_db

    try:
        tokens = [
            create_access_token(str(uid), {"role": UserRole.USER.value}) for uid in user_ids
        ]
        barrier = threading.Barrier(10)

        def _book(token: str) -> int:
            with TestClient(app) as local_client:
                barrier.wait(timeout=5)
                resp = local_client.post(
                    f"/api/events/{event_id}/book",
                    json={"tickets": 1},
                    headers={"Authorization": f"Bearer {token}"},
                )
                return resp.status_code

        with ThreadPoolExecutor(max_workers=10) as pool:
            statuses = list(pool.map(_book, tokens))

        assert statuses.count(201) == 5
        assert statuses.count(409) == 5

        with Session(bind=test_engine) as verify_db:
            persisted_event = verify_db.scalar(select(Event).where(Event.id == event_id))
            total_tickets_booked = verify_db.scalar(
                select(func.coalesce(func.sum(Booking.tickets), 0)).where(
                    Booking.event_id == event_id
                )
            )
            assert persisted_event is not None
            assert persisted_event.available_seats == 0
            assert total_tickets_booked == 5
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
