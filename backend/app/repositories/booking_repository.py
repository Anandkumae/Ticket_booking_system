import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload

from app.models import Booking, BookingStatus, Event


class BookingRepository:
    """Database access methods for atomic inventory reservation and bookings."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def reserve_seats_atomically(
        self,
        *,
        event_id: uuid.UUID,
        tickets: int,
        now: datetime,
    ) -> Decimal | None:
        """Atomically decrement available_seats only if event is upcoming and has enough seats.

        Returns the event's ticket_price when the conditional UPDATE matches the row,
        or None if the event is missing, started/past, or lacks sufficient seats.
        """
        stmt = (
            update(Event)
            .where(
                Event.id == event_id,
                Event.event_datetime > now,
                Event.available_seats >= tickets,
            )
            .values(available_seats=Event.available_seats - tickets)
            .returning(Event.ticket_price)
        )
        return self.db.scalar(stmt)

    def get_event(self, event_id: uuid.UUID) -> Event | None:
        """Fetch an event row by ID for diagnostic error reporting."""
        return self.db.scalar(select(Event).where(Event.id == event_id))

    def insert_booking(
        self,
        *,
        user_id: uuid.UUID,
        event_id: uuid.UUID,
        tickets: int,
        total_price: Decimal,
    ) -> Booking:
        """Insert a confirmed booking row within the active transaction."""
        booking = Booking(
            user_id=user_id,
            event_id=event_id,
            tickets=tickets,
            total_price=total_price,
            status=BookingStatus.CONFIRMED.value,
        )
        self.db.add(booking)
        self.db.flush()
        return booking

    def get_booking(self, booking_id: uuid.UUID) -> Booking | None:
        """Fetch a booking by UUID."""
        return self.db.scalar(select(Booking).where(Booking.id == booking_id))

    def get_booking_by_idempotency_key(
        self, idempotency_key: str
    ) -> Booking | None:
        """Fetch a booking by its idempotency key (for idempotent confirm)."""
        return self.db.scalar(
            select(Booking).where(Booking.idempotency_key == idempotency_key)
        )

    def list_user_bookings(
        self,
        *,
        user_id: uuid.UUID,
        page: int,
        page_size: int,
    ) -> tuple[list[Booking], int]:
        """List a user's bookings ordered newest-first with event details."""
        total = int(
            self.db.scalar(
                select(func.count())
                .select_from(Booking)
                .where(Booking.user_id == user_id)
            )
            or 0
        )
        stmt = (
            select(Booking)
            .options(joinedload(Booking.event))
            .where(Booking.user_id == user_id)
            .order_by(Booking.booked_at.desc(), Booking.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list(self.db.scalars(stmt).all())
        return items, total

    def transition_booking_to_cancelled(
        self,
        *,
        booking_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Booking | None:
        """Atomically transition a user's confirmed booking to cancelled."""
        stmt = (
            update(Booking)
            .where(
                Booking.id == booking_id,
                Booking.user_id == user_id,
                Booking.status == BookingStatus.CONFIRMED.value,
            )
            .values(status=BookingStatus.CANCELLED.value)
            .returning(Booking)
        ).execution_options(populate_existing=True)
        return self.db.scalar(stmt)

    def restore_event_seats(
        self,
        *,
        event_id: uuid.UUID,
        tickets: int,
        now: datetime,
    ) -> uuid.UUID | None:
        """Atomically restore seats only if the event has not yet started."""
        stmt = (
            update(Event)
            .where(
                Event.id == event_id,
                Event.event_datetime > now,
            )
            .values(available_seats=Event.available_seats + tickets)
            .returning(Event.id)
        )
        return self.db.scalar(stmt)
