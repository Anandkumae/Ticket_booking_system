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


def _register_and_login(
    client: TestClient, *, name: str, email: str, password: str = "StrongPass123!"
) -> dict[str, str]:
    reg = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg.status_code == 201
    return _auth_headers(client, email=email, password=password)


def _create_event_and_booking(
    client: TestClient,
    db_session: Session,
    *,
    event_code: str = "CANC-EVT-1",
    available_seats: int = 10,
    book_tickets: int = 3,
    owner_email: str = "owner@example.com",
) -> tuple[dict, dict, dict[str, str]]:
    bootstrap_admin(
        db=db_session,
        name="Cancel Admin",
        email="canceladmin@example.com",
        password="AdminPassword123!",
    )
    admin_headers = _auth_headers(
        client, email="canceladmin@example.com", password="AdminPassword123!"
    )
    dt = (datetime.now(UTC) + timedelta(days=5)).isoformat()
    event_resp = client.post(
        "/api/events",
        json={
            "event_code": event_code,
            "name": "Symphony Evening",
            "venue": "Civic Auditorium",
            "category": "Music",
            "event_datetime": dt,
            "ticket_price": "40.00",
            "available_seats": available_seats,
        },
        headers=admin_headers,
    )
    assert event_resp.status_code == 201
    event_data = event_resp.json()

    owner_headers = _register_and_login(client, name="Owner User", email=owner_email)
    booking_resp = client.post(
        f"/api/events/{event_data['id']}/book",
        json={"tickets": book_tickets},
        headers=owner_headers,
    )
    assert booking_resp.status_code == 201
    return event_data, booking_resp.json(), owner_headers


def test_cancel_booking_success_and_restores_seats(
    client: TestClient, db_session: Session
) -> None:
    """Owner cancels a confirmed booking: status becomes cancelled and seats are restored."""
    event, booking, owner_headers = _create_event_and_booking(
        client, db_session, available_seats=10, book_tickets=3
    )

    resp = client.post(
        f"/api/bookings/{booking['id']}/cancel",
        headers=owner_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == booking["id"]
    assert data["status"] == BookingStatus.CANCELLED.value

    # Soft cancellation: booking row remains in PostgreSQL.
    persisted_booking = db_session.scalar(
        select(Booking).where(Booking.id == uuid.UUID(booking["id"]))
    )
    assert persisted_booking is not None
    assert persisted_booking.status == BookingStatus.CANCELLED.value
    assert db_session.scalar(select(func.count()).select_from(Booking)) == 1

    persisted_event = db_session.scalar(
        select(Event).where(Event.id == uuid.UUID(event["id"]))
    )
    assert persisted_event is not None
    assert persisted_event.available_seats == 10


def test_other_user_cannot_cancel_booking(
    client: TestClient, db_session: Session
) -> None:
    """Another authenticated user receives 403 and inventory is unchanged."""
    event, booking, _ = _create_event_and_booking(
        client, db_session, event_code="CANC-OWN", available_seats=10, book_tickets=2
    )
    other_headers = _register_and_login(
        client, name="Other User", email="other@example.com"
    )

    resp = client.post(
        f"/api/bookings/{booking['id']}/cancel",
        headers=other_headers,
    )
    assert resp.status_code == 403

    persisted_booking = db_session.scalar(
        select(Booking).where(Booking.id == uuid.UUID(booking["id"]))
    )
    persisted_event = db_session.scalar(
        select(Event).where(Event.id == uuid.UUID(event["id"]))
    )
    assert persisted_booking is not None
    assert persisted_booking.status == BookingStatus.CONFIRMED.value
    assert persisted_event is not None
    assert persisted_event.available_seats == 8


def test_cancel_nonexistent_booking_returns_404(client: TestClient) -> None:
    """Cancelling a nonexistent booking UUID returns 404 Not Found."""
    user_headers = _register_and_login(
        client, name="Missing Check", email="missing@example.com"
    )
    resp = client.post(
        f"/api/bookings/{uuid.uuid4()}/cancel",
        headers=user_headers,
    )
    assert resp.status_code == 404


def test_cancel_unauthenticated_returns_401(
    client: TestClient, db_session: Session
) -> None:
    """Unauthenticated request to cancel a booking returns 401 Unauthorized."""
    _, booking, _ = _create_event_and_booking(
        client, db_session, event_code="CANC-UNAUTH"
    )
    resp = client.post(f"/api/bookings/{booking['id']}/cancel")
    assert resp.status_code == 401


def test_cancel_already_cancelled_booking_rejected(
    client: TestClient, db_session: Session
) -> None:
    """Repeated cancellation returns 409 Conflict and does not double-restore seats."""
    event, booking, owner_headers = _create_event_and_booking(
        client, db_session, event_code="CANC-DUP", available_seats=10, book_tickets=4
    )

    first = client.post(f"/api/bookings/{booking['id']}/cancel", headers=owner_headers)
    assert first.status_code == 200

    second = client.post(f"/api/bookings/{booking['id']}/cancel", headers=owner_headers)
    assert second.status_code == 409

    persisted_event = db_session.scalar(
        select(Event).where(Event.id == uuid.UUID(event["id"]))
    )
    assert persisted_event is not None
    assert persisted_event.available_seats == 10


def test_cancel_started_or_past_event_rejected(
    client: TestClient, db_session: Session
) -> None:
    """Booking for an already-started event cannot be cancelled and keeps seats unchanged."""
    owner_headers = _register_and_login(
        client, name="Late User", email="latecancel@example.com"
    )
    user = db_session.scalar(select(User).where(User.email == "latecancel@example.com"))
    assert user is not None

    past_event = Event(
        event_code="CANC-PAST",
        name="Started Show",
        venue="Old Hall",
        category="Music",
        event_datetime=datetime.now(UTC) - timedelta(minutes=5),
        ticket_price=Decimal("30.00"),
        available_seats=6,
    )
    db_session.add(past_event)
    db_session.flush()

    booking = Booking(
        user_id=user.id,
        event_id=past_event.id,
        tickets=4,
        total_price=Decimal("120.00"),
        status=BookingStatus.CONFIRMED.value,
    )
    db_session.add(booking)
    db_session.commit()

    resp = client.post(
        f"/api/bookings/{booking.id}/cancel",
        headers=owner_headers,
    )
    assert resp.status_code == 400

    db_session.refresh(booking)
    db_session.refresh(past_event)
    assert booking.status == BookingStatus.CONFIRMED.value
    assert past_event.available_seats == 6


def test_failure_during_cancellation_rolls_back_atomically(
    test_engine: Engine,
) -> None:
    """A failure after marking booking cancelled rolls back status and keeps seats unchanged."""
    from app.repositories.booking_repository import BookingRepository
    from app.services.booking_service import BookingService

    with Session(bind=test_engine) as setup_db:
        user = User(
            name="Cancel Rollback",
            email="cancelrb@example.com",
            password_hash=hash_password("StrongPass123!"),
            role=UserRole.USER.value,
        )
        event = Event(
            event_code="CANC-RB-EVT",
            name="Rollback Cancel Show",
            venue="Stage One",
            category="Music",
            event_datetime=datetime.now(UTC) + timedelta(days=5),
            ticket_price=Decimal("35.00"),
            available_seats=7,
        )
        setup_db.add_all([user, event])
        setup_db.flush()

        booking = Booking(
            user_id=user.id,
            event_id=event.id,
            tickets=3,
            total_price=Decimal("105.00"),
            status=BookingStatus.CONFIRMED.value,
        )
        setup_db.add(booking)
        setup_db.commit()
        user_id, event_id, booking_id = user.id, event.id, booking.id

    try:
        with Session(bind=test_engine) as tx_db:
            repo = BookingRepository(tx_db)

            def _explode_on_restore(*args, **kwargs):
                raise RuntimeError("Simulated DB error during seat restoration")

            repo.restore_event_seats = _explode_on_restore  # type: ignore[method-assign]
            service = BookingService(repo)
            with pytest.raises(RuntimeError, match="Simulated DB error"):
                service.cancel_booking(booking_id=booking_id, user_id=user_id)

        with Session(bind=test_engine) as verify_db:
            persisted_booking = verify_db.scalar(
                select(Booking).where(Booking.id == booking_id)
            )
            persisted_event = verify_db.scalar(select(Event).where(Event.id == event_id))
            assert persisted_booking is not None
            assert persisted_booking.status == BookingStatus.CONFIRMED.value
            assert persisted_event is not None
            assert persisted_event.available_seats == 7
    finally:
        with Session(bind=test_engine) as cleanup_db:
            cleanup_db.query(Booking).filter(Booking.id == booking_id).delete()
            cleanup_db.query(Event).filter(Event.id == event_id).delete()
            cleanup_db.query(User).filter(User.id == user_id).delete()
            cleanup_db.commit()


def test_simultaneous_cancellation_requests_restore_seats_only_once(
    test_engine: Engine,
) -> None:
    """5 concurrent cancel requests on one booking: 1 returns 200, 4 return 409."""
    with Session(bind=test_engine) as setup_db:
        user = User(
            name="Concurrent Canceller",
            email="conccancel@example.com",
            password_hash=hash_password("StrongPass123!"),
            role=UserRole.USER.value,
        )
        event = Event(
            event_code="CONC-CANC-1",
            name="Concurrent Cancel Show",
            venue="Grand Arena",
            category="Music",
            event_datetime=datetime.now(UTC) + timedelta(days=5),
            ticket_price=Decimal("50.00"),
            available_seats=6,
        )
        setup_db.add_all([user, event])
        setup_db.flush()

        booking = Booking(
            user_id=user.id,
            event_id=event.id,
            tickets=4,
            total_price=Decimal("200.00"),
            status=BookingStatus.CONFIRMED.value,
        )
        setup_db.add(booking)
        setup_db.commit()
        user_id, event_id, booking_id = user.id, event.id, booking.id

    def _override_real_db():
        with Session(bind=test_engine) as req_db:
            yield req_db

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_real_db

    try:
        token = create_access_token(str(user_id), {"role": UserRole.USER.value})
        workers = 5
        barrier = threading.Barrier(workers)

        def _cancel(_: int) -> int:
            with TestClient(app) as local_client:
                barrier.wait(timeout=5)
                resp = local_client.post(
                    f"/api/bookings/{booking_id}/cancel",
                    headers={"Authorization": f"Bearer {token}"},
                )
                return resp.status_code

        with ThreadPoolExecutor(max_workers=workers) as pool:
            statuses = list(pool.map(_cancel, range(workers)))

        assert statuses.count(200) == 1
        assert statuses.count(409) == 4

        with Session(bind=test_engine) as verify_db:
            persisted_booking = verify_db.scalar(
                select(Booking).where(Booking.id == booking_id)
            )
            persisted_event = verify_db.scalar(select(Event).where(Event.id == event_id))
            assert persisted_booking is not None
            assert persisted_booking.status == BookingStatus.CANCELLED.value
            assert persisted_event is not None
            assert persisted_event.available_seats == 10
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

        with Session(bind=test_engine) as cleanup_db:
            cleanup_db.query(Booking).filter(Booking.id == booking_id).delete()
            cleanup_db.query(Event).filter(Event.id == event_id).delete()
            cleanup_db.query(User).filter(User.id == user_id).delete()
            cleanup_db.commit()
