import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import AdminUserDep, EventServiceDep
from app.schemas.event import (
    AddSeatsRequest,
    EventCreateRequest,
    EventResponse,
    EventUpdateRequest,
    PaginatedEventsResponse,
)
from app.services.event_service import (
    DuplicateEventCodeError,
    EventHasBookingsError,
    EventNotFoundError,
    InvalidSearchRangeError,
)

router = APIRouter(prefix="/events", tags=["events"])


@router.post(
    "",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_event(
    payload: EventCreateRequest,
    _: AdminUserDep,
    event_service: EventServiceDep,
) -> EventResponse:
    """Create a new event (admin only)."""
    try:
        event = event_service.create_event(payload)
    except DuplicateEventCodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return EventResponse.model_validate(event)


@router.get("", response_model=PaginatedEventsResponse)
def list_events(
    event_service: EventServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
) -> PaginatedEventsResponse:
    """List upcoming events with pagination."""
    return event_service.list_upcoming_events(page=page, page_size=page_size)


@router.get("/search", response_model=PaginatedEventsResponse)
def search_events(
    event_service: EventServiceDep,
    name: Annotated[str | None, Query(max_length=200)] = None,
    venue: Annotated[str | None, Query(max_length=200)] = None,
    city: Annotated[str | None, Query(max_length=100)] = None,
    category: Annotated[str | None, Query(max_length=100)] = None,
    start_date: Annotated[datetime | None, Query()] = None,
    end_date: Annotated[datetime | None, Query()] = None,
    min_price: Annotated[Decimal | None, Query(ge=0)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0)] = None,
    include_past: Annotated[bool, Query()] = False,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
) -> PaginatedEventsResponse:
    """Search events by optional filters with pagination."""
    try:
        return event_service.search_events(
            name=name,
            venue=venue,
            city=city,
            category=category,
            start_date=start_date,
            end_date=end_date,
            min_price=min_price,
            max_price=max_price,
            include_past=include_past,
            page=page,
            page_size=page_size,
        )
    except InvalidSearchRangeError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.get("/{event_id}", response_model=EventResponse)
def get_event(
    event_id: uuid.UUID,
    event_service: EventServiceDep,
) -> EventResponse:
    """Fetch full details for a single event."""
    try:
        event = event_service.get_event(event_id)
    except EventNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return EventResponse.model_validate(event)


@router.put("/{event_id}", response_model=EventResponse)
def update_event(
    event_id: uuid.UUID,
    payload: EventUpdateRequest,
    _: AdminUserDep,
    event_service: EventServiceDep,
) -> EventResponse:
    """Update an existing event (admin only)."""
    try:
        event = event_service.update_event(event_id, payload)
    except EventNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except DuplicateEventCodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return EventResponse.model_validate(event)


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(
    event_id: uuid.UUID,
    _: AdminUserDep,
    event_service: EventServiceDep,
) -> None:
    """Delete an event when it has no associated bookings (admin only)."""
    try:
        event_service.delete_event(event_id)
    except EventNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except EventHasBookingsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post("/{event_id}/add-seats", response_model=EventResponse)
def add_seats(
    event_id: uuid.UUID,
    payload: AddSeatsRequest,
    _: AdminUserDep,
    event_service: EventServiceDep,
) -> EventResponse:
    """Add seats to an event's available capacity (admin only)."""
    try:
        event = event_service.add_seats(event_id, payload)
    except EventNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return EventResponse.model_validate(event)
