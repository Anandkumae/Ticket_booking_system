import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import BookingServiceDep, CheckoutServiceDep, CurrentUserDep
from app.schemas.booking import (
    BookingCreateRequest,
    BookingResponse,
    CheckoutStartRequest,
    CheckoutStartResponse,
    ConfirmBookingRequest,
    ConfirmBookingResponse,
    PaginatedBookingsResponse,
)
from app.services.booking_service import (
    BookingAlreadyCancelledError,
    BookingEventNotFoundError,
    BookingNotFoundError,
    BookingOwnershipError,
    EventAlreadyStartedError,
    InsufficientSeatsError,
)
from app.services.checkout_service import (
    CheckoutNotFoundError,
    DemoPaymentFailureError,
)
from app.services.checkout_service import (
    EventAlreadyStartedError as CheckoutEventAlreadyStartedError,
)
from app.services.checkout_service import InsufficientSeatsError as CheckoutInsufficientSeatsError

router = APIRouter(tags=["bookings"])


@router.get("/bookings/my", response_model=PaginatedBookingsResponse)
def list_my_bookings(
    current_user: CurrentUserDep,
    booking_service: BookingServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginatedBookingsResponse:
    """List the authenticated user's bookings with associated event details."""
    return booking_service.list_user_bookings(
        user_id=current_user.id,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/events/{event_id}/checkout",
    response_model=CheckoutStartResponse,
    status_code=status.HTTP_200_OK,
)
def start_checkout(
    event_id: uuid.UUID,
    payload: CheckoutStartRequest,
    current_user: CurrentUserDep,
    checkout_service: CheckoutServiceDep,
) -> CheckoutStartResponse:
    """Start a checkout session: validate event and inventory, return idempotency key.

    No seats are reserved yet. No booking is created. The client must call
    /checkout/confirm to finalize.
    """
    try:
        return checkout_service.start_checkout(
            user_id=current_user.id,
            event_id=event_id,
            tickets=payload.tickets,
        )
    except CheckoutNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except CheckoutEventAlreadyStartedError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except CheckoutInsufficientSeatsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post(
    "/events/{event_id}/checkout/confirm",
    response_model=ConfirmBookingResponse,
    status_code=status.HTTP_201_CREATED,
)
def confirm_booking(
    event_id: uuid.UUID,
    payload: ConfirmBookingRequest,
    current_user: CurrentUserDep,
    checkout_service: CheckoutServiceDep,
) -> ConfirmBookingResponse:
    """Confirm the booking: process demo payment, create booking + tickets atomically.

    Idempotent: repeated requests with the same idempotency key return the
    existing booking without creating duplicates.
    """
    try:
        return checkout_service.confirm_booking(
            user_id=current_user.id,
            event_id=event_id,
            tickets=payload.tickets,
            idempotency_key=payload.idempotency_key,
            demo_payment_method=payload.demo_payment_method,
            attendee_name=payload.attendee_name,
        )
    except CheckoutNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except CheckoutEventAlreadyStartedError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except CheckoutInsufficientSeatsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except DemoPaymentFailureError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post(
    "/events/{event_id}/book",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
)
def book_event_tickets(
    event_id: uuid.UUID,
    payload: BookingCreateRequest,
    current_user: CurrentUserDep,
    booking_service: BookingServiceDep,
) -> BookingResponse:
    """Reserve seats and create a confirmed booking atomically for the current user."""
    try:
        booking = booking_service.book_tickets(
            user_id=current_user.id,
            event_id=event_id,
            tickets=payload.tickets,
        )
    except BookingEventNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except EventAlreadyStartedError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except InsufficientSeatsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return BookingResponse.model_validate(booking)


@router.post(
    "/bookings/{booking_id}/cancel",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
)
def cancel_booking(
    booking_id: uuid.UUID,
    current_user: CurrentUserDep,
    booking_service: BookingServiceDep,
) -> BookingResponse:
    """Cancel a confirmed booking owned by the current user and restore seats."""
    try:
        booking = booking_service.cancel_booking(
            booking_id=booking_id,
            user_id=current_user.id,
        )
    except BookingNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except BookingOwnershipError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except BookingAlreadyCancelledError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except EventAlreadyStartedError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return BookingResponse.model_validate(booking)
