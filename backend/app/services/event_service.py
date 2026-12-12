import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.exc import IntegrityError

from app.models import Event
from app.repositories.event_repository import EventRepository
from app.schemas.event import (
    AddSeatsRequest,
    EventCreateRequest,
    EventResponse,
    EventUpdateRequest,
    PaginatedEventsResponse,
    normalize_utc_datetime,
)


class EventNotFoundError(Exception):
    """Raised when the requested event does not exist."""


class DuplicateEventCodeError(Exception):
    """Raised when an event_code already belongs to another event."""


class EventHasBookingsError(Exception):
    """Raised when attempting to delete an event referenced by bookings."""


class InvalidSearchRangeError(Exception):
    """Raised when date or price search bounds are inverted."""


class EventService:
    """Business logic for event administration, listing, and search."""

    def __init__(self, event_repository: EventRepository) -> None:
        self.event_repository = event_repository

    def create_event(self, payload: EventCreateRequest) -> Event:
        """Create a new event while enforcing unique event codes."""
        if self.event_repository.get_by_code(payload.event_code) is not None:
            raise DuplicateEventCodeError(
                f"Event with code '{payload.event_code}' already exists"
            )
        try:
            return self.event_repository.create(payload)
        except IntegrityError as exc:
            self.event_repository.db.rollback()
            raise DuplicateEventCodeError(
                f"Event with code '{payload.event_code}' already exists"
            ) from exc

    def get_event(self, event_id: uuid.UUID) -> Event:
        """Fetch a single event by UUID."""
        event = self.event_repository.get_by_id(event_id)
        if event is None:
            raise EventNotFoundError("Event not found")
        return event

    def update_event(self, event_id: uuid.UUID, payload: EventUpdateRequest) -> Event:
        """Update an existing event under a row lock while preserving code uniqueness."""
        event = self.event_repository.get_by_id(event_id, for_update=True)
        if event is None:
            raise EventNotFoundError("Event not found")

        existing_with_code = self.event_repository.get_by_code(payload.event_code)
        if existing_with_code is not None and existing_with_code.id != event.id:
            raise DuplicateEventCodeError(
                f"Event with code '{payload.event_code}' already exists"
            )

        try:
            return self.event_repository.update(event, payload)
        except IntegrityError as exc:
            self.event_repository.db.rollback()
            raise DuplicateEventCodeError(
                f"Event with code '{payload.event_code}' already exists"
            ) from exc

    def delete_event(self, event_id: uuid.UUID) -> None:
        """Delete an event only if it has no historical booking records."""
        event = self.event_repository.get_by_id(event_id, for_update=True)
        if event is None:
            raise EventNotFoundError("Event not found")

        if self.event_repository.has_bookings(event.id):
            raise EventHasBookingsError(
                "Cannot delete an event that has existing bookings"
            )

        try:
            self.event_repository.delete(event)
        except IntegrityError as exc:
            self.event_repository.db.rollback()
            raise EventHasBookingsError(
                "Cannot delete an event that has existing bookings"
            ) from exc

    def add_seats(self, event_id: uuid.UUID, payload: AddSeatsRequest) -> Event:
        """Atomically increase available seats for an event."""
        event = self.event_repository.get_by_id(event_id, for_update=True)
        if event is None:
            raise EventNotFoundError("Event not found")
        return self.event_repository.increment_seats(event, payload.seats)

    def list_upcoming_events(
        self,
        *,
        page: int,
        page_size: int,
    ) -> PaginatedEventsResponse:
        """List upcoming events with pagination."""
        events, total = self.event_repository.list_upcoming(
            now=datetime.now(UTC),
            page=page,
            page_size=page_size,
        )
        return PaginatedEventsResponse.build(
            items=[EventResponse.model_validate(event) for event in events],
            total=total,
            page=page,
            page_size=page_size,
        )

    def search_events(
        self,
        *,
        name: str | None = None,
        venue: str | None = None,
        city: str | None = None,
        category: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        min_price: Decimal | None = None,
        max_price: Decimal | None = None,
        include_past: bool = False,
        page: int = 1,
        page_size: int = 10,
    ) -> PaginatedEventsResponse:
        """Validate filter ranges and search events with pagination."""
        normalized_start = (
            normalize_utc_datetime(start_date) if start_date is not None else None
        )
        normalized_end = (
            normalize_utc_datetime(end_date) if end_date is not None else None
        )

        if (
            normalized_start is not None
            and normalized_end is not None
            and normalized_start > normalized_end
        ):
            raise InvalidSearchRangeError("start_date cannot be after end_date")

        if min_price is not None and max_price is not None and min_price > max_price:
            raise InvalidSearchRangeError("min_price cannot be greater than max_price")

        events, total = self.event_repository.search(
            now=datetime.now(UTC),
            name=name,
            venue=venue,
            city=city,
            category=category,
            start_date=normalized_start,
            end_date=normalized_end,
            min_price=min_price,
            max_price=max_price,
            include_past=include_past,
            page=page,
            page_size=page_size,
        )
        return PaginatedEventsResponse.build(
            items=[EventResponse.model_validate(event) for event in events],
            total=total,
            page=page,
            page_size=page_size,
        )
