import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Booking, Event
from app.schemas.event import EventCreateRequest, EventUpdateRequest


def _escape_like(value: str) -> str:
    """Escape SQL LIKE wildcards so literal characters match safely."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class EventRepository:
    """Database access methods for Event persistence, locking, and search."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(
        self,
        event_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Event | None:
        """Fetch an event by UUID, optionally acquiring a row-level lock."""
        stmt = select(Event).where(Event.id == event_id)
        if for_update:
            stmt = stmt.with_for_update()
        return self.db.scalar(stmt)

    def get_by_code(self, event_code: str) -> Event | None:
        """Fetch an event by its unique event_code."""
        return self.db.scalar(select(Event).where(Event.event_code == event_code))

    def create(self, payload: EventCreateRequest) -> Event:
        """Persist a new event row."""
        event = Event(
            event_code=payload.event_code,
            name=payload.name,
            description=payload.description,
            venue=payload.venue,
            city=payload.city,
            category=payload.category,
            event_datetime=payload.event_datetime,
            ticket_price=payload.ticket_price,
            total_capacity=payload.total_capacity,
            available_seats=payload.available_seats,
        )
        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)
        return event

    def update(self, event: Event, payload: EventUpdateRequest) -> Event:
        """Apply updated fields to an existing event row and commit."""
        event.event_code = payload.event_code
        event.name = payload.name
        event.description = payload.description
        event.venue = payload.venue
        event.city = payload.city
        event.category = payload.category
        event.event_datetime = payload.event_datetime
        event.ticket_price = payload.ticket_price
        event.total_capacity = payload.total_capacity
        event.available_seats = payload.available_seats
        self.db.commit()
        self.db.refresh(event)
        return event

    def increment_seats(self, event: Event, seats: int) -> Event:
        """Increase available seats on a locked event row and commit."""
        event.available_seats += seats
        self.db.commit()
        self.db.refresh(event)
        return event

    def has_bookings(self, event_id: uuid.UUID) -> bool:
        """Return True if at least one booking references the given event."""
        booking_id = self.db.scalar(
            select(Booking.id).where(Booking.event_id == event_id).limit(1)
        )
        return booking_id is not None

    def delete(self, event: Event) -> None:
        """Delete an event row from PostgreSQL."""
        self.db.delete(event)
        self.db.commit()

    def list_upcoming(
        self,
        *,
        now: datetime,
        page: int,
        page_size: int,
    ) -> tuple[list[Event], int]:
        """Return paginated upcoming events ordered chronologically."""
        return self._paginated_query(
            conditions=[Event.event_datetime >= now],
            page=page,
            page_size=page_size,
        )

    def search(
        self,
        *,
        now: datetime,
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
    ) -> tuple[list[Event], int]:
        """Filter and paginate events directly in PostgreSQL."""
        conditions = []
        if not include_past and start_date is None:
            conditions.append(Event.event_datetime >= now)
        if name is not None and name.strip():
            escaped = _escape_like(name.strip())
            conditions.append(Event.name.ilike(f"%{escaped}%", escape="\\"))
        if venue is not None and venue.strip():
            escaped = _escape_like(venue.strip())
            conditions.append(Event.venue.ilike(f"%{escaped}%", escape="\\"))
        if city is not None and city.strip():
            conditions.append(func.lower(Event.city) == city.strip().lower())
        if category is not None and category.strip():
            conditions.append(func.lower(Event.category) == category.strip().lower())
        if start_date is not None:
            conditions.append(Event.event_datetime >= start_date)
        if end_date is not None:
            conditions.append(Event.event_datetime <= end_date)
        if min_price is not None:
            conditions.append(Event.ticket_price >= min_price)
        if max_price is not None:
            conditions.append(Event.ticket_price <= max_price)

        return self._paginated_query(
            conditions=conditions,
            page=page,
            page_size=page_size,
        )

    def _paginated_query(
        self,
        *,
        conditions: list,
        page: int,
        page_size: int,
    ) -> tuple[list[Event], int]:
        count_stmt = select(func.count()).select_from(Event).where(*conditions)
        total = int(self.db.scalar(count_stmt) or 0)

        items_stmt = (
            select(Event)
            .where(*conditions)
            .order_by(Event.event_datetime.asc(), Event.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list(self.db.scalars(items_stmt).all())
        return items, total
