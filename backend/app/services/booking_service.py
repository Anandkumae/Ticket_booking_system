import logging
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from app.models import Booking
from app.repositories.booking_repository import BookingRepository
from app.schemas.booking import BookingDetailResponse, PaginatedBookingsResponse

logger = logging.getLogger("app.booking")


class BookingEventNotFoundError(Exception):
    """Raised when booking is attempted for a nonexistent event."""


class EventAlreadyStartedError(Exception):
    """Raised when booking is attempted for a past or already-started event."""


class InsufficientSeatsError(Exception):
    """Raised when requested ticket count exceeds available seats."""


class BookingNotFoundError(Exception):
    """Raised when the target booking does not exist."""


class BookingOwnershipError(Exception):
    """Raised when a user attempts to cancel someone else's booking."""


class BookingAlreadyCancelledError(Exception):
    """Raised when attempting to cancel a booking that is already cancelled."""


class BookingService:
    """Transactional booking orchestration ensuring concurrency-safe reservations."""

    def __init__(self, booking_repository: BookingRepository) -> None:
        self.booking_repository = booking_repository

    def book_tickets(
        self,
        *,
        user_id: uuid.UUID,
        event_id: uuid.UUID,
        tickets: int,
    ) -> Booking:
        """Atomically reserve seats and persist a confirmed booking in one transaction."""
        now = datetime.now(UTC)
        try:
            ticket_price = self.booking_repository.reserve_seats_atomically(
                event_id=event_id,
                tickets=tickets,
                now=now,
            )

            if ticket_price is None:
                event = self.booking_repository.get_event(event_id)
                self.booking_repository.db.rollback()
                if event is None:
                    raise BookingEventNotFoundError("Event not found")
                if event.event_datetime <= now:
                    raise EventAlreadyStartedError(
                        "Cannot book an event that has already started or passed"
                    )
                raise InsufficientSeatsError("Insufficient available seats")

            total_price = (ticket_price * tickets).quantize(Decimal("0.01"))
            booking = self.booking_repository.insert_booking(
                user_id=user_id,
                event_id=event_id,
                tickets=tickets,
                total_price=total_price,
            )
            self.booking_repository.db.commit()
            self.booking_repository.db.refresh(booking)
            logger.info(
                "Booking confirmed id=%s user_id=%s event_id=%s tickets=%d",
                booking.id,
                user_id,
                event_id,
                tickets,
            )
            return booking
        except Exception:
            self.booking_repository.db.rollback()
            raise

    def cancel_booking(
        self,
        *,
        booking_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Booking:
        """Atomically cancel a confirmed booking before event start and restore seats."""
        now = datetime.now(UTC)
        try:
            cancelled_booking = self.booking_repository.transition_booking_to_cancelled(
                booking_id=booking_id,
                user_id=user_id,
            )

            if cancelled_booking is None:
                existing = self.booking_repository.get_booking(booking_id)
                self.booking_repository.db.rollback()
                if existing is None:
                    raise BookingNotFoundError("Booking not found")
                if existing.user_id != user_id:
                    raise BookingOwnershipError(
                        "You do not have permission to cancel this booking"
                    )
                raise BookingAlreadyCancelledError("Booking is already cancelled")

            # Mark all associated tickets as cancelled
            for ticket in cancelled_booking.tickets_rel or []:
                ticket.status = "cancelled"
                self.booking_repository.db.add(ticket)

            restored_event_id = self.booking_repository.restore_event_seats(
                event_id=cancelled_booking.event_id,
                tickets=cancelled_booking.tickets,
                now=now,
            )
            if restored_event_id is None:
                self.booking_repository.db.rollback()
                raise EventAlreadyStartedError(
                    "Cannot cancel a booking after the event has started"
                )

            self.booking_repository.db.commit()
            self.booking_repository.db.refresh(cancelled_booking)
            logger.info(
                "Booking cancelled id=%s user_id=%s event_id=%s restored_tickets=%d",
                cancelled_booking.id,
                user_id,
                cancelled_booking.event_id,
                cancelled_booking.tickets,
            )
            return cancelled_booking
        except Exception:
            self.booking_repository.db.rollback()
            raise

    def list_user_bookings(
        self,
        *,
        user_id: uuid.UUID,
        page: int,
        page_size: int,
    ) -> PaginatedBookingsResponse:
        """Return paginated bookings belonging to the given user."""
        bookings, total = self.booking_repository.list_user_bookings(
            user_id=user_id,
            page=page,
            page_size=page_size,
        )
        return PaginatedBookingsResponse.build(
            items=[BookingDetailResponse.model_validate(b) for b in bookings],
            total=total,
            page=page,
            page_size=page_size,
        )
