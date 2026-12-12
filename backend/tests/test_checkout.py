import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import cast
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import (
    Booking,
    Event,
    PaymentStatus,
    Ticket,
    TicketStatus,
    User,
    UserRole,
)
from app.repositories.booking_repository import BookingRepository
from app.services.auth_service import bootstrap_admin
from app.services.ticket_service import TicketService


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
    event_code: str = "CHECK-EVT-1",
    ticket_price: str = "49.99",
    available_seats: int = 10,
    days_ahead: int = 7,
) -> dict:
    bootstrap_admin(
        db=db_session,
        name="Checkout Admin",
        email="checkoutadmin@example.com",
        password="AdminPassword123!",
    )
    admin_headers = _auth_headers(
        client, email="checkoutadmin@example.com", password="AdminPassword123!"
    )
    dt = (datetime.now(UTC) + timedelta(days=days_ahead)).isoformat()
    resp = client.post(
        "/api/events",
        json={
            "event_code": event_code,
            "name": "Checkout Show",
            "venue": "Main Arena",
            "city": "Mumbai",
            "category": "Music",
            "event_datetime": dt,
            "ticket_price": ticket_price,
            "available_seats": available_seats,
            "description": "A demo checkout event.",
            "total_capacity": available_seats,
        },
        headers=admin_headers,
    )
    assert resp.status_code == 201
    return resp.json()


def test_booking_ticket_pdf_generates_with_default_reportlab_fonts() -> None:
    """Generated ticket text must be encodable by ReportLab's built-in fonts."""
    event_id = uuid.uuid4()
    booking_id = uuid.uuid4()
    booking = Booking(
        id=booking_id,
        user_id=uuid.uuid4(),
        event_id=event_id,
        tickets=1,
        total_price=Decimal("49.99"),
        booking_reference="PDF-TEST-1",
    )
    event = Event(
        id=event_id,
        event_code="PDF-TEST-1",
        name="PDF Regression",
        venue="Main Hall",
        category="Music",
        event_datetime=datetime.now(UTC) + timedelta(days=1),
        ticket_price=Decimal("49.99"),
        available_seats=1,
    )
    ticket = Ticket(
        id=uuid.uuid4(),
        booking_id=booking_id,
        ticket_code="PDF-TICKET-1",
        attendee_name="Ticket Guest",
        status=TicketStatus.ACTIVE.value,
        verification_token_hash="unused-test-hash",
    )
    service = TicketService(booking_repository=cast(BookingRepository, None))

    pdf_bytes = service.generate_booking_pdf(booking, event, [ticket])

    assert pdf_bytes.startswith(b"%PDF-")


def test_ticket_verification_returns_public_event_details(monkeypatch) -> None:
    ticket_code = "VERIFY-TICKET-1"
    booking_id = uuid.uuid4()
    event_datetime = datetime.now(UTC) + timedelta(days=1)
    ticket = SimpleNamespace(
        ticket_code=ticket_code,
        status=TicketStatus.ACTIVE.value,
        booking_id=booking_id,
        attendee_name="Alex Guest",
    )
    booking = SimpleNamespace(
        status="confirmed",
        event_id=uuid.uuid4(),
    )
    event = SimpleNamespace(
        name="Verification Event",
        event_datetime=event_datetime,
        venue="Main Hall",
    )
    repository = Mock(spec=BookingRepository)
    repository.get_booking.return_value = booking
    repository.get_event.return_value = event
    service = TicketService(booking_repository=repository)
    monkeypatch.setattr(
        service,
        "get_ticket_by_token",
        lambda token: ticket if token == ticket_code else None,
    )

    result = service.verify_ticket(ticket_code)

    assert result == {
        "ticket_code": ticket_code,
        "status": TicketStatus.ACTIVE.value,
        "event_name": "Verification Event",
        "event_datetime": event_datetime.isoformat(),
        "venue": "Main Hall",
        "attendee_name": "Alex G.",
    }


def test_authenticated_ticket_download_returns_pdf_with_cors(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    tmp_path,
) -> None:
    """The download endpoint saves PDFs and preserves CORS on success and errors."""
    event = _create_event_via_api(client, db_session, event_code="PDF-HTTP-1")
    user_headers = _create_user_and_headers(client, email="pdf-download@example.com")
    checkout = client.post(
        f"/api/events/{event['id']}/checkout",
        json={"tickets": 1},
        headers=user_headers,
    )
    assert checkout.status_code == 200
    confirmation = client.post(
        f"/api/events/{event['id']}/checkout/confirm",
        json={
            "idempotency_key": checkout.json()["idempotency_key"],
            "demo_payment_method": "upi_demo",
            "tickets": 1,
        },
        headers=user_headers,
    )
    assert confirmation.status_code == 201
    monkeypatch.setattr(
        "app.services.ticket_service.TICKETS_DIR", str(tmp_path)
    )

    response = client.get(
        f"/api/bookings/{confirmation.json()['booking_id']}/tickets/download",
        headers={**user_headers, "Origin": "http://localhost:5173"},
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.content.startswith(b"%PDF-")
    saved_pdf = tmp_path / f"booking_{confirmation.json()['booking_id']}.pdf"
    assert saved_pdf.is_file()
    assert saved_pdf.read_bytes() == response.content

    def fail_pdf_generation(*_args) -> bytes:
        raise RuntimeError("simulated PDF generation failure")

    monkeypatch.setattr(TicketService, "generate_booking_pdf", fail_pdf_generation)
    with TestClient(app, raise_server_exceptions=False) as error_client:
        error_response = error_client.get(
            f"/api/bookings/{confirmation.json()['booking_id']}/tickets/download",
            headers={**user_headers, "Origin": "http://localhost:5173"},
        )

    assert error_response.status_code == 500
    assert error_response.headers["access-control-allow-origin"] == "http://localhost:5173"


# ---------------------------------------------------------------------------
# Checkout start tests
# ---------------------------------------------------------------------------


def test_checkout_start_returns_session_and_idempotency_key(
    client: TestClient, db_session: Session
) -> None:
    """Checkout start validates event and returns idempotency key without booking."""
    event = _create_event_via_api(
        client, db_session, ticket_price="250.00", available_seats=5
    )
    user_headers = _create_user_and_headers(client, email="checkout1@example.com")

    resp = client.post(
        f"/api/events/{event['id']}/checkout",
        json={"tickets": 2},
        headers=user_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["event_id"] == event["id"]
    assert data["tickets"] == 2
    assert Decimal(str(data["total_price"])) == Decimal("500.00")
    assert "idempotency_key" in data
    assert len(data["idempotency_key"]) > 0

    assert db_session.scalar(select(func.count()).select_from(Booking)) == 0
    db_event = db_session.scalar(select(Event).where(Event.id == uuid.UUID(event["id"])))
    assert db_event.available_seats == 5


def test_checkout_start_past_event_rejected(
    client: TestClient, db_session: Session
) -> None:
    """Checkout start for a past event returns 400."""
    past_event = Event(
        event_code="CHECK-PAST",
        name="Past Show",
        venue="Old Hall",
        category="Music",
        event_datetime=datetime.now(UTC) - timedelta(minutes=1),
        ticket_price=Decimal("25.00"),
        available_seats=10,
    )
    db_session.add(past_event)
    db_session.commit()

    user_headers = _create_user_and_headers(client, email="checkoutpast@example.com")
    resp = client.post(
        f"/api/events/{past_event.id}/checkout",
        json={"tickets": 1},
        headers=user_headers,
    )
    assert resp.status_code == 400


def test_checkout_start_insufficient_inventory_rejected(
    client: TestClient, db_session: Session
) -> None:
    """Checkout start with more tickets than available returns 409."""
    event = _create_event_via_api(
        client, db_session, event_code="CHECK-LOW", available_seats=2
    )
    user_headers = _create_user_and_headers(client, email="checkoutlow@example.com")

    resp = client.post(
        f"/api/events/{event['id']}/checkout",
        json={"tickets": 5},
        headers=user_headers,
    )
    assert resp.status_code == 409


def test_checkout_start_invalid_quantity_rejected(
    client: TestClient, db_session: Session
) -> None:
    """Zero or negative ticket quantity returns 422."""
    event = _create_event_via_api(
        client, db_session, event_code="CHECK-BADQTY", available_seats=10
    )
    user_headers = _create_user_and_headers(client, email="checkoutbadqty@example.com")

    resp = client.post(
        f"/api/events/{event['id']}/checkout",
        json={"tickets": 0},
        headers=user_headers,
    )
    assert resp.status_code == 422


def test_checkout_start_nonexistent_event_returns_404(
    client: TestClient,
) -> None:
    """Checkout start for a missing event returns 404."""
    user_headers = _create_user_and_headers(client)
    resp = client.post(
        f"/api/events/{uuid.uuid4()}/checkout",
        json={"tickets": 1},
        headers=user_headers,
    )
    assert resp.status_code == 404


def test_checkout_start_unauthenticated_returns_401(
    client: TestClient, db_session: Session
) -> None:
    """Unauthenticated checkout start returns 401."""
    event = _create_event_via_api(client, db_session, event_code="CHECK-NOAUTH")
    resp = client.post(f"/api/events/{event['id']}/checkout", json={"tickets": 1})
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Confirm booking tests
# ---------------------------------------------------------------------------


def test_successful_checkout_and_confirm(
    client: TestClient, db_session: Session
) -> None:
    """Full checkout flow: start, confirm with demo payment, booking + tickets created."""
    event = _create_event_via_api(
        client, db_session, ticket_price="300.00", available_seats=10
    )
    user_headers = _create_user_and_headers(client, email="confirm1@example.com")

    start_resp = client.post(
        f"/api/events/{event['id']}/checkout",
        json={"tickets": 2},
        headers=user_headers,
    )
    assert start_resp.status_code == 200
    idempotency_key = start_resp.json()["idempotency_key"]

    confirm_resp = client.post(
        f"/api/events/{event['id']}/checkout/confirm",
        json={
            "idempotency_key": idempotency_key,
            "demo_payment_method": "upi_demo",
            "tickets": 2,
            "attendee_name": "Rahul Sharma",
        },
        headers=user_headers,
    )
    assert confirm_resp.status_code == 201
    data = confirm_resp.json()
    assert data["tickets"] == 2
    assert Decimal(str(data["total_price"])) == Decimal("600.00")
    assert data["payment_status"] == PaymentStatus.DEMO_SUCCESS.value
    assert data["demo_payment_method"] == "upi_demo"
    assert data["booking_reference"] is not None
    assert len(data["ticket_codes"]) == 2

    db_event = db_session.scalar(select(Event).where(Event.id == uuid.UUID(event["id"])))
    assert db_event.available_seats == 8

    booking = db_session.scalar(select(Booking).where(Booking.id == uuid.UUID(data["booking_id"])))
    assert booking is not None
    assert booking.payment_status == PaymentStatus.DEMO_SUCCESS.value
    assert booking.idempotency_key == idempotency_key

    tickets = list(db_session.scalars(select(Ticket).where(Ticket.booking_id == booking.id)).all())
    assert len(tickets) == 2
    for t in tickets:
        assert t.status == TicketStatus.ACTIVE.value
        assert t.ticket_code is not None
        assert t.verification_token_hash is not None


def test_confirm_duplicate_idempotency_key_returns_existing(
    client: TestClient, db_session: Session
) -> None:
    """Repeated confirmation with same idempotency key returns the same booking (no duplicate)."""
    event = _create_event_via_api(
        client, db_session, ticket_price="200.00", available_seats=10
    )
    user_headers = _create_user_and_headers(client, email="idem1@example.com")

    start_resp = client.post(
        f"/api/events/{event['id']}/checkout",
        json={"tickets": 1},
        headers=user_headers,
    )
    idempotency_key = start_resp.json()["idempotency_key"]

    resp1 = client.post(
        f"/api/events/{event['id']}/checkout/confirm",
        json={
            "idempotency_key": idempotency_key,
            "demo_payment_method": "upi_demo",
            "tickets": 1,
        },
        headers=user_headers,
    )
    assert resp1.status_code == 201
    booking_id_1 = resp1.json()["booking_id"]

    resp2 = client.post(
        f"/api/events/{event['id']}/checkout/confirm",
        json={
            "idempotency_key": idempotency_key,
            "demo_payment_method": "upi_demo",
            "tickets": 1,
        },
        headers=user_headers,
    )
    assert resp2.status_code == 201
    assert resp2.json()["booking_id"] == booking_id_1

    count = db_session.scalar(select(func.count()).select_from(Booking))
    assert count == 1
    db_event = db_session.scalar(select(Event).where(Event.id == uuid.UUID(event["id"])))
    assert db_event.available_seats == 9


def test_demo_payment_failure_no_booking_seats_restored(
    client: TestClient, db_session: Session
) -> None:
    """Demo payment failure: no booking created, seats unchanged, retry allowed."""
    event = _create_event_via_api(
        client, db_session, ticket_price="150.00", available_seats=5
    )
    user_headers = _create_user_and_headers(client, email="payfail@example.com")

    start_resp = client.post(
        f"/api/events/{event['id']}/checkout",
        json={"tickets": 2},
        headers=user_headers,
    )
    idempotency_key = start_resp.json()["idempotency_key"]

    resp = client.post(
        f"/api/events/{event['id']}/checkout/confirm",
        json={
            "idempotency_key": idempotency_key,
            "demo_payment_method": "card_demo_fail",
            "tickets": 2,
        },
        headers=user_headers,
    )
    assert resp.status_code == 400
    assert "payment" in resp.json()["detail"].lower()

    count = db_session.scalar(select(func.count()).select_from(Booking))
    assert count == 0
    db_event = db_session.scalar(select(Event).where(Event.id == uuid.UUID(event["id"])))
    assert db_event.available_seats == 5

    # Retry with a different idempotency key and successful payment
    start_resp2 = client.post(
        f"/api/events/{event['id']}/checkout",
        json={"tickets": 1},
        headers=user_headers,
    )
    idempotency_key2 = start_resp2.json()["idempotency_key"]
    resp2 = client.post(
        f"/api/events/{event['id']}/checkout/confirm",
        json={
            "idempotency_key": idempotency_key2,
            "demo_payment_method": "upi_demo",
            "tickets": 1,
        },
        headers=user_headers,
    )
    assert resp2.status_code == 201


def test_ticket_created_with_unique_code_and_token(
    client: TestClient, db_session: Session
) -> None:
    """Each ticket has a unique ticket_code and verification_token_hash."""
    event = _create_event_via_api(
        client, db_session, ticket_price="100.00", available_seats=10
    )
    user_headers = _create_user_and_headers(client, email="ticketuniq@example.com")

    start_resp = client.post(
        f"/api/events/{event['id']}/checkout",
        json={"tickets": 3},
        headers=user_headers,
    )
    idem_key = start_resp.json()["idempotency_key"]

    confirm_resp = client.post(
        f"/api/events/{event['id']}/checkout/confirm",
        json={
            "idempotency_key": idem_key,
            "demo_payment_method": "upi_demo",
            "tickets": 3,
            "attendee_name": "Priya Patel",
        },
        headers=user_headers,
    )
    assert confirm_resp.status_code == 201
    ticket_codes = confirm_resp.json()["ticket_codes"]
    assert len(ticket_codes) == 3
    assert len(set(ticket_codes)) == 3

    booking = db_session.scalar(
        select(Booking).where(Booking.id == uuid.UUID(confirm_resp.json()["booking_id"]))
    )
    tickets = list(db_session.scalars(select(Ticket).where(Ticket.booking_id == booking.id)).all())
    token_hashes = [t.verification_token_hash for t in tickets]
    assert len(set(token_hashes)) == 3


def test_cancelled_ticket_verification_fails(
    client: TestClient, db_session: Session
) -> None:
    """After cancellation, tickets are marked cancelled and inventory restored."""
    event = _create_event_via_api(
        client, db_session, ticket_price="100.00", available_seats=10
    )
    user_headers = _create_user_and_headers(client, email="ticketcancel@example.com")

    start_resp = client.post(
        f"/api/events/{event['id']}/checkout",
        json={"tickets": 1},
        headers=user_headers,
    )
    idem_key = start_resp.json()["idempotency_key"]

    confirm_resp = client.post(
        f"/api/events/{event['id']}/checkout/confirm",
        json={
            "idempotency_key": idem_key,
            "demo_payment_method": "upi_demo",
            "tickets": 1,
        },
        headers=user_headers,
    )
    assert confirm_resp.status_code == 201
    booking_id = confirm_resp.json()["booking_id"]

    booking = db_session.scalar(select(Booking).where(Booking.id == uuid.UUID(booking_id)))
    ticket = db_session.scalar(
        select(Ticket).where(Ticket.booking_id == booking.id).limit(1)
    )
    assert ticket.status == TicketStatus.ACTIVE.value

    cancel_resp = client.post(
        f"/api/bookings/{booking_id}/cancel",
        headers=user_headers,
    )
    assert cancel_resp.status_code == 200

    db_session.expire_all()
    ticket = db_session.scalar(
        select(Ticket).where(Ticket.booking_id == booking.id).limit(1)
    )
    assert ticket.status == TicketStatus.CANCELLED.value

    db_event = db_session.scalar(select(Event).where(Event.id == uuid.UUID(event["id"])))
    assert db_event.available_seats == 10


def test_concurrent_checkout_last_seats_only_one_succeeds(
    test_engine: Engine,
) -> None:
    """Two simultaneous confirmations for 4 out of 5 seats: exactly one succeeds."""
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
            event_code="CONC-CHECK-5-4",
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

        def _checkout_and_confirm(token: str) -> int:
            with TestClient(app) as local_client:
                headers = {"Authorization": f"Bearer {token}"}
                barrier.wait(timeout=5)
                start = local_client.post(
                    f"/api/events/{event_id}/checkout",
                    json={"tickets": 4},
                    headers=headers,
                )
                if start.status_code != 200:
                    return start.status_code
                idem_key = start.json()["idempotency_key"]
                confirm = local_client.post(
                    f"/api/events/{event_id}/checkout/confirm",
                    json={
                        "idempotency_key": idem_key,
                        "demo_payment_method": "upi_demo",
                        "tickets": 4,
                    },
                    headers=headers,
                )
                return confirm.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(_checkout_and_confirm, [token_a, token_b]))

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