import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import Response

from app.api.deps import CurrentUserDep, DbSessionDep, SettingsDep
from app.core.config import Settings
from app.models import Booking, Event, Ticket, TicketStatus
from app.repositories.booking_repository import BookingRepository
from app.schemas.ticket import TicketVerifyResponse
from app.services.ticket_service import TicketService

router = APIRouter(tags=["tickets"])


def _get_ticket_service(db, settings: Settings) -> TicketService:
    repository = BookingRepository(db)
    return TicketService(booking_repository=repository)


@router.get(
    "/bookings/{booking_id}/tickets/download",
    status_code=status.HTTP_200_OK,
)
def download_tickets(
    booking_id: uuid.UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
) -> Response:
    """Download a PDF with all tickets for a booking.

    Only the booking owner can download. Returns application/pdf.
    """
    repository = BookingRepository(db)
    ticket_service = TicketService(booking_repository=repository)

    booking = repository.get_booking(booking_id)
    if booking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found",
        )
    if booking.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to download these tickets",
        )
    if booking.status != "confirmed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tickets are not available for cancelled bookings",
        )

    tickets = list(
        db.query(Ticket)
        .filter(Ticket.booking_id == booking_id)
        .all()
    )
    if not tickets:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No tickets found for this booking",
        )

    event = db.query(Event).filter(Event.id == booking.event_id).first()
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )

    pdf_bytes = ticket_service.generate_booking_pdf(booking, event, tickets)
    ticket_service.save_pdf(booking_id, pdf_bytes)

    filename = f"ticket_{booking.booking_reference or booking_id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@router.get(
    "/tickets/verify/{token}",
    response_model=TicketVerifyResponse,
    status_code=status.HTTP_200_OK,
)
def verify_ticket(
    token: str,
    settings: SettingsDep,
) -> TicketVerifyResponse:
    """Public ticket verification endpoint.

    Verifies a ticket by its token and returns minimal public info.
    No authentication required.
    """
    from app.core.database import SessionLocal

    db = SessionLocal()
    try:
        repository = BookingRepository(db)
        ticket_service = TicketService(booking_repository=repository)

        result = ticket_service.verify_ticket(token)
        if result is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Invalid or cancelled ticket",
            )

        return TicketVerifyResponse(**result)
    finally:
        db.close()