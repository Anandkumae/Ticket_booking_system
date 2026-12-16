import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Booking, BookingStatus, Event, User, UserRole


def test_application_tables_enable_row_level_security(db_session: Session) -> None:
    """Untrusted database roles cannot access application tables without policies."""
    table_names = ("users", "events", "bookings", "tickets")

    rls_state = {
        table_name: db_session.execute(
            text(
                """
                SELECT c.relrowsecurity, count(p.policyname)
                FROM pg_class AS c
                LEFT JOIN pg_policies AS p
                    ON p.schemaname = 'public' AND p.tablename = c.relname
                WHERE c.oid = to_regclass(:table_name)
                GROUP BY c.relrowsecurity
                """
            ),
            {"table_name": f"public.{table_name}"},
        ).one()
        for table_name in table_names
    }

    assert all(enabled and policy_count == 0 for enabled, policy_count in rls_state.values())


def _make_user(
    *,
    email: str = "alice@example.com",
    role: str = UserRole.USER.value,
) -> User:
    return User(
        name="Alice Smith",
        email=email,
        password_hash="hashed-password-placeholder",
        role=role,
    )


def _make_event(
    *,
    event_code: str = "EVT-2026-001",
    ticket_price: Decimal = Decimal("49.99"),
    available_seats: int = 100,
) -> Event:
    return Event(
        event_code=event_code,
        name="Synthwave Live",
        venue="Grand Hall",
        category="Music",
        event_datetime=datetime.now(UTC) + timedelta(days=30),
        ticket_price=ticket_price,
        available_seats=available_seats,
    )


def test_create_user_event_and_booking_relationships(db_session: Session) -> None:
    """User, Event, and Booking persist UUIDs, Decimals, TZ timestamps, and relationships."""
    user = _make_user()
    event = _make_event()
    db_session.add_all([user, event])
    db_session.flush()

    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=2,
        total_price=Decimal("99.98"),
        status=BookingStatus.CONFIRMED.value,
    )
    db_session.add(booking)
    db_session.commit()
    db_session.refresh(user)
    db_session.refresh(event)
    db_session.refresh(booking)

    assert isinstance(user.id, uuid.UUID)
    assert isinstance(event.id, uuid.UUID)
    assert isinstance(booking.id, uuid.UUID)

    assert user.created_at.tzinfo is not None
    assert event.event_datetime.tzinfo is not None
    assert booking.booked_at.tzinfo is not None

    assert event.ticket_price == Decimal("49.99")
    assert booking.total_price == Decimal("99.98")

    assert booking.user.id == user.id
    assert booking.event.id == event.id
    assert [b.id for b in user.bookings] == [booking.id]
    assert [b.id for b in event.bookings] == [booking.id]


def test_user_unique_email_constraint(db_session: Session) -> None:
    """Database enforces unique user emails."""
    db_session.add(_make_user(email="dup@example.com"))
    db_session.commit()

    db_session.add(_make_user(email="dup@example.com"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_event_unique_code_constraint(db_session: Session) -> None:
    """Database enforces unique event codes."""
    db_session.add(_make_event(event_code="UNIQUE-101"))
    db_session.commit()

    db_session.add(_make_event(event_code="UNIQUE-101"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_user_invalid_role_rejected(db_session: Session) -> None:
    """Database check constraint rejects invalid user roles."""
    db_session.add(_make_user(email="badrole@example.com", role="superadmin"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_event_negative_ticket_price_rejected(db_session: Session) -> None:
    """Database check constraint rejects negative ticket prices."""
    db_session.add(_make_event(event_code="NEG-PRICE", ticket_price=Decimal("-0.01")))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_event_negative_available_seats_rejected(db_session: Session) -> None:
    """Database check constraint rejects negative available seat counts."""
    db_session.add(_make_event(event_code="NEG-SEATS", available_seats=-1))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


@pytest.mark.parametrize("bad_tickets", [0, -3])
def test_booking_non_positive_tickets_rejected(
    db_session: Session, bad_tickets: int
) -> None:
    """Database check constraint requires booking ticket quantity to be positive."""
    user = _make_user(email=f"t{bad_tickets}@example.com")
    event = _make_event(event_code=f"EVT-T-{bad_tickets}")
    db_session.add_all([user, event])
    db_session.commit()

    db_session.add(
        Booking(
            user_id=user.id,
            event_id=event.id,
            tickets=bad_tickets,
            total_price=Decimal("0.00"),
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_booking_negative_total_price_rejected(db_session: Session) -> None:
    """Database check constraint rejects negative booking total prices."""
    user = _make_user(email="negprice@example.com")
    event = _make_event(event_code="EVT-NEG-TOT")
    db_session.add_all([user, event])
    db_session.commit()

    db_session.add(
        Booking(
            user_id=user.id,
            event_id=event.id,
            tickets=1,
            total_price=Decimal("-10.00"),
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_booking_invalid_status_rejected(db_session: Session) -> None:
    """Database check constraint rejects unknown booking statuses."""
    user = _make_user(email="badstatus@example.com")
    event = _make_event(event_code="EVT-BAD-STAT")
    db_session.add_all([user, event])
    db_session.commit()

    db_session.add(
        Booking(
            user_id=user.id,
            event_id=event.id,
            tickets=1,
            total_price=Decimal("49.99"),
            status="pending",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_booking_requires_existing_user_and_event(db_session: Session) -> None:
    """Foreign key constraints reject bookings referencing missing users or events."""
    db_session.add(
        Booking(
            user_id=uuid.uuid4(),
            event_id=uuid.uuid4(),
            tickets=1,
            total_price=Decimal("25.00"),
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_deleting_event_or_user_with_bookings_is_restricted(db_session: Session) -> None:
    """ON DELETE RESTRICT prevents orphaning or deleting historical bookings."""
    user = _make_user(email="keep@example.com")
    event_with_booking = _make_event(event_code="EVT-KEEP")
    event_without_booking = _make_event(event_code="EVT-EMPTY")
    db_session.add_all([user, event_with_booking, event_without_booking])
    db_session.flush()

    booking = Booking(
        user_id=user.id,
        event_id=event_with_booking.id,
        tickets=1,
        total_price=Decimal("49.99"),
    )
    db_session.add(booking)
    db_session.commit()

    db_session.delete(event_with_booking)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    db_session.delete(user)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # An event with zero bookings can be deleted safely.
    db_session.delete(event_without_booking)
    db_session.commit()
