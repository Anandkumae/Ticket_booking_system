import math
import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, StrictInt


class BookingStatus(StrEnum):
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class PaymentStatus(StrEnum):
    PENDING = "pending"
    DEMO_SUCCESS = "demo_success"
    DEMO_FAILED = "demo_failed"


class TicketStatus(StrEnum):
    ACTIVE = "active"
    CANCELLED = "cancelled"


class BookingCreateRequest(BaseModel):
    """Request payload for booking tickets for an event."""

    tickets: StrictInt = Field(ge=1)


class BookingResponse(BaseModel):
    """Persisted booking confirmation returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    event_id: uuid.UUID
    tickets: int
    total_price: Decimal
    booked_at: datetime
    status: str
    booking_reference: str | None = None
    payment_status: str
    demo_payment_method: str | None = None


class BookingEventSummary(BaseModel):
    """Summary of the event associated with a user's booking."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_code: str
    name: str
    venue: str
    category: str
    event_datetime: datetime
    ticket_price: Decimal


class TicketResponse(BaseModel):
    """Individual ticket record returned with a booking."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ticket_code: str
    booking_id: uuid.UUID
    attendee_name: str | None = None
    status: str
    created_at: datetime


class BookingDetailResponse(BookingResponse):
    """Booking record enriched with associated event details and tickets."""

    event: BookingEventSummary
    ticket_items: list[TicketResponse] = []


class PaginatedBookingsResponse(BaseModel):
    """Paginated list of a user's bookings."""

    items: list[BookingDetailResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

    @classmethod
    def build(
        cls,
        *,
        items: list[BookingDetailResponse],
        total: int,
        page: int,
        page_size: int,
    ) -> "PaginatedBookingsResponse":
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return cls(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )


class CheckoutStartRequest(BaseModel):
    """Request to start a checkout session: reserve seats without confirming."""

    tickets: StrictInt = Field(ge=1)


class CheckoutStartResponse(BaseModel):
    """Returned after seats are reserved; client must confirm to finalize."""

    event_id: uuid.UUID
    event_name: str
    event_datetime: datetime
    venue: str
    city: str | None = None
    ticket_price: Decimal
    tickets: int
    subtotal: Decimal
    total_price: Decimal
    idempotency_key: str
    expires_at: datetime


class ConfirmBookingRequest(BaseModel):
    """Final confirmation payload processed by the backend."""

    idempotency_key: str = Field(min_length=1)
    demo_payment_method: str = Field(min_length=1)
    tickets: int = Field(ge=1)
    attendee_name: str | None = Field(default=None, max_length=200)
    attendee_email: str | None = Field(default=None, max_length=255)
    attendee_phone: str | None = Field(default=None, max_length=50)


class ConfirmBookingResponse(BaseModel):
    """Returned after a successful confirmed booking."""

    model_config = ConfigDict(from_attributes=True)

    booking_id: uuid.UUID
    booking_reference: str
    event_id: uuid.UUID
    event_name: str
    event_datetime: datetime
    venue: str
    city: str | None = None
    tickets: int
    total_price: Decimal
    payment_status: str
    demo_payment_method: str | None = None
    ticket_codes: list[str]


class PaymentResult(StrEnum):
    DEMO_SUCCESS = "demo_success"
    DEMO_FAILED = "demo_failed"
