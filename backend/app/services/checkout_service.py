import logging
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.core.security import hash_password
from app.models import (
    Booking,
    Event,
    PaymentStatus,
    Ticket,
    TicketStatus,
)
from app.repositories.booking_repository import BookingRepository
from app.schemas.booking import (
    CheckoutStartResponse,
    ConfirmBookingResponse,
)
from app.services.ticket_service import TicketService

logger = logging.getLogger("app.checkout")

_DEMO_FAILURE_SUFFIX = "_fail"
_DEMO_PENDING_SUFFIX = "_pending"


class CheckoutNotFoundError(Exception):
    pass


class EventAlreadyStartedError(Exception):
    pass


class InsufficientSeatsError(Exception):
    pass


class DemoPaymentFailureError(Exception):
    pass


class CheckoutService:
    def __init__(
        self,
        booking_repository: BookingRepository,
        ticket_service: TicketService,
    ) -> None:
        self.booking_repository = booking_repository
        self.ticket_service = ticket_service

    def start_checkout(
        self,
        *,
        user_id: uuid.UUID,
        event_id: uuid.UUID,
        tickets: int,
    ) -> CheckoutStartResponse:
        now = datetime.now(UTC)
        event = self.booking_repository.get_event(event_id)
        if event is None:
            raise CheckoutNotFoundError("Event not found")
        if event.event_datetime <= now:
            raise EventAlreadyStartedError("Event already started")
        if event.available_seats < tickets:
            raise InsufficientSeatsError("Insufficient available seats")

        idempotency_key = str(uuid.uuid4())
        expires_at = now + timedelta(minutes=15)
        ticket_price = event.ticket_price
        total_price = (ticket_price * tickets).quantize(Decimal("0.01"))

        logger.info(
            "Checkout started user_id=%s event_id=%s tickets=%d",
            user_id, event_id, tickets,
        )

        return CheckoutStartResponse(
            event_id=event.id,
            event_name=event.name,
            event_datetime=event.event_datetime,
            venue=event.venue,
            city=event.city,
            ticket_price=ticket_price,
            tickets=tickets,
            subtotal=total_price,
            total_price=total_price,
            idempotency_key=idempotency_key,
            expires_at=expires_at,
        )

    def confirm_booking(
        self,
        *,
        user_id: uuid.UUID,
        event_id: uuid.UUID,
        tickets: int,
        idempotency_key: str,
        demo_payment_method: str,
        attendee_name: str | None = None,
    ) -> ConfirmBookingResponse:
        now = datetime.now(UTC)

        existing = self.booking_repository.get_booking_by_idempotency_key(idempotency_key)
        if existing is not None:
            logger.info("Idempotent confirm: returning existing booking id=%s", existing.id)
            return self._build_confirm_response(existing)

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
                    raise CheckoutNotFoundError("Event not found")
                if event.event_datetime <= now:
                    raise EventAlreadyStartedError("Event already started")
                raise InsufficientSeatsError("Insufficient available seats")

            payment_status = self._process_demo_payment(demo_payment_method)

            if payment_status != PaymentStatus.DEMO_SUCCESS.value:
                self.booking_repository.db.rollback()
                raise DemoPaymentFailureError(
                    f"Demo payment failed: {demo_payment_method}"
                )

            total_price = (ticket_price * tickets).quantize(Decimal("0.01"))
            booking_reference = f"BK-{uuid.uuid4().hex[:8].upper()}"

            booking = self.booking_repository.insert_booking(
                user_id=user_id,
                event_id=event_id,
                tickets=tickets,
                total_price=total_price,
            )
            booking.booking_reference = booking_reference
            booking.payment_status = payment_status
            booking.demo_payment_method = demo_payment_method
            booking.idempotency_key = idempotency_key
            self.booking_repository.db.flush()

            ticket_codes: list[str] = []
            for i in range(tickets):
                ticket_code = f"TKT-{uuid.uuid4().hex[:8].upper()}"
                verification_token = self.ticket_service.generate_verification_token()
                token_hash = hash_password(verification_token)
                ticket = Ticket(
                    ticket_code=ticket_code,
                    booking_id=booking.id,
                    attendee_name=attendee_name,
                    verification_token_hash=token_hash,
                    status=TicketStatus.ACTIVE.value,
                )
                self.booking_repository.db.add(ticket)
                ticket_codes.append(ticket_code)

            self.booking_repository.db.commit()
            self.booking_repository.db.refresh(booking)

            logger.info(
                "Booking confirmed id=%s reference=%s tickets=%d total=%s",
                booking.id, booking_reference, tickets, total_price,
            )

            return ConfirmBookingResponse(
                booking_id=booking.id,
                booking_reference=booking_reference,
                event_id=booking.event_id,
                event_name=booking.event.name if booking.event else "",
                event_datetime=booking.event.event_datetime if booking.event else now,
                venue=booking.event.venue if booking.event else "",
                city=booking.event.city if booking.event else None,
                tickets=booking.tickets,
                total_price=booking.total_price,
                payment_status=booking.payment_status,
                demo_payment_method=booking.demo_payment_method,
                ticket_codes=ticket_codes,
            )

        except DemoPaymentFailureError:
            raise
        except Exception:
            self.booking_repository.db.rollback()
            raise

    def _process_demo_payment(self, demo_payment_method: str) -> str:
        logger.info("Processing demo payment: method=%s", demo_payment_method)
        if demo_payment_method.endswith(_DEMO_FAILURE_SUFFIX):
            return PaymentStatus.DEMO_FAILED.value
        if demo_payment_method.endswith(_DEMO_PENDING_SUFFIX):
            return PaymentStatus.PENDING.value
        return PaymentStatus.DEMO_SUCCESS.value

    def _build_confirm_response(self, booking: Booking) -> ConfirmBookingResponse:
        ticket_codes = [
            t.ticket_code for t in (booking.tickets_rel or [])
        ]
        return ConfirmBookingResponse(
            booking_id=booking.id,
            booking_reference=booking.booking_reference or "",
            event_id=booking.event_id,
            event_name=booking.event.name if booking.event else "",
            event_datetime=booking.event.event_datetime if booking.event else datetime.now(UTC),
            venue=booking.event.venue if booking.event else "",
            city=booking.event.city if booking.event else None,
            tickets=booking.tickets,
            total_price=booking.total_price,
            payment_status=booking.payment_status,
            demo_payment_method=booking.demo_payment_method,
            ticket_codes=ticket_codes,
        )