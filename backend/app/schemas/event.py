import math
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _strip_non_blank(value: str, field_label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_label} cannot be blank")
    return cleaned


def normalize_utc_datetime(value: datetime) -> datetime:
    """Normalize naive datetimes to UTC and convert timezone-aware values to UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class _EventPayloadBase(BaseModel):
    event_code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    venue: str = Field(min_length=1, max_length=200)
    city: str | None = Field(default=None, max_length=100)
    category: str = Field(min_length=1, max_length=100)
    event_datetime: datetime
    ticket_price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    total_capacity: int | None = Field(default=None, ge=0)
    available_seats: int = Field(ge=0)

    @field_validator("event_code")
    @classmethod
    def validate_event_code(cls, value: str) -> str:
        return _strip_non_blank(value, "Event code")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _strip_non_blank(value, "Event name")

    @field_validator("venue")
    @classmethod
    def validate_venue(cls, value: str) -> str:
        return _strip_non_blank(value, "Venue")

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str) -> str:
        return _strip_non_blank(value, "Category")

    @field_validator("event_datetime")
    @classmethod
    def validate_event_datetime(cls, value: datetime) -> datetime:
        return normalize_utc_datetime(value)


class EventCreateRequest(_EventPayloadBase):
    """Admin payload for creating a new event."""


class EventUpdateRequest(_EventPayloadBase):
    """Admin payload for replacing an existing event."""


class AddSeatsRequest(BaseModel):
    """Admin payload for adding seats to an event."""

    seats: int = Field(gt=0)


class EventResponse(BaseModel):
    """Public representation of an event."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_code: str
    name: str
    description: str | None = None
    venue: str
    city: str | None = None
    category: str
    event_datetime: datetime
    ticket_price: Decimal
    total_capacity: int | None = None
    available_seats: int


class PaginatedEventsResponse(BaseModel):
    """Paginated event list returned by listing and search endpoints."""

    items: list[EventResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

    @classmethod
    def build(
        cls,
        *,
        items: list[EventResponse],
        total: int,
        page: int,
        page_size: int,
    ) -> "PaginatedEventsResponse":
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return cls(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
