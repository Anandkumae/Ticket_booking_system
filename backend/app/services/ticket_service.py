import io
import logging
import os
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.models import Booking, Event, Ticket, TicketStatus
from app.repositories.booking_repository import BookingRepository

logger = logging.getLogger("app.ticket")

TICKETS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "generated_tickets")
os.makedirs(TICKETS_DIR, exist_ok=True)


class TicketService:
    """Service for generating tickets, QR codes, and PDF downloads."""

    def __init__(
        self,
        booking_repository: BookingRepository,
    ) -> None:
        self.booking_repository = booking_repository

    def generate_verification_token(self) -> str:
        """Generate a unique, unpredictable verification token for a ticket."""
        return str(uuid.uuid4())

    def generate_qr_code(self, verification_token: str) -> bytes:
        """Generate a QR code image (PNG bytes) encoding only the verification token.

        The QR code does NOT contain personal or payment information.
        """
        qr = qrcode.QRCode(version=1, box_size=10, border=4)
        qr.add_data(verification_token)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    def generate_booking_pdf(
        self,
        booking: Booking,
        event: Event,
        tickets: list[Ticket],
    ) -> bytes:
        """Generate a PDF with one ticket per attendee."""
        buf = io.BytesIO()
        page_width, page_height = letter

        c = canvas.Canvas(buf, pagesize=letter)

        for idx, ticket in enumerate(tickets):
            if idx > 0:
                c.showPage()

            c.setFillColor(colors.HexColor("#0f172a"))
            c.rect(0, 0, page_width, page_height, stroke=0, fill=1)

            c.setStrokeColor(colors.HexColor("#3b82f6"))
            c.setLineWidth(3)
            c.rect(30, 30, page_width - 60, page_height - 60, stroke=1, fill=0)

            c.setFillColor(colors.HexColor("#3b82f6"))
            c.setFont("Helvetica-Bold", 24)
            c.drawString(60, page_height - 80, "EVENT TICKET")

            c.setFillColor(colors.white)
            c.setFont("Helvetica", 12)
            c.drawString(60, page_height - 110, "Incubyte Event Ticket Booking System")

            y = page_height - 160
            c.setFillColor(colors.HexColor("#94a3b8"))
            c.setFont("Helvetica-Bold", 10)
            c.drawString(60, y, "EVENT")
            c.setFillColor(colors.white)
            c.setFont("Helvetica-Bold", 16)
            c.drawString(60, y - 20, event.name)

            c.setFillColor(colors.HexColor("#94a3b8"))
            c.setFont("Helvetica", 10)
            c.drawString(60, y - 45, "DATE & TIME")
            c.setFillColor(colors.white)
            c.setFont("Helvetica", 12)
            c.drawString(60, y - 60, event.event_datetime.strftime("%B %d, %Y at %I:%M %p"))

            c.setFillColor(colors.HexColor("#94a3b8"))
            c.setFont("Helvetica", 10)
            c.drawString(60, y - 85, "VENUE")
            c.setFillColor(colors.white)
            c.setFont("Helvetica", 12)
            venue_line = f"{event.venue}"
            if event.city:
                venue_line += f", {event.city}"
            c.drawString(60, y - 100, venue_line)

            c.setFillColor(colors.HexColor("#94a3b8"))
            c.setFont("Helvetica-Bold", 10)
            c.drawString(60, y - 130, "TICKET DETAILS")

            c.setFillColor(colors.white)
            c.setFont("Helvetica", 12)
            c.drawString(60, y - 150, f"Booking Reference: {booking.booking_reference}")
            c.drawString(60, y - 170, f"Ticket Code: {ticket.ticket_code}")
            c.drawString(60, y - 190, f"Seat #{idx + 1} of {len(tickets)}")
            c.drawString(60, y - 210, f"Status: {ticket.status.title()}")

            if ticket.attendee_name:
                c.drawString(60, y - 230, f"Attendee: {ticket.attendee_name}")

            c.setFillColor(colors.HexColor("#94a3b8"))
            c.setFont("Helvetica", 10)
            c.drawString(60, y - 255, "PRICE")
            c.setFillColor(colors.white)
            c.setFont("Helvetica", 12)
            c.drawString(60, y - 270, f"₹{event.ticket_price}")

            qr_token = self._get_verification_token(ticket)
            if qr_token:
                qr_img = self.generate_qr_code(qr_token)
                qr_buf = io.BytesIO(qr_img)
                qr_size = 120
                qr_x = page_width - 60 - qr_size
                qr_y = page_height - 80 - qr_size
                c.drawImage(ImageReader(qr_buf), qr_x, qr_y, qr_size, qr_size)

                c.setFillColor(colors.white)
                c.setFont("Helvetica", 8)
                c.drawCentredString(qr_x + qr_size / 2, qr_y - 12, "Scan to verify")

            c.setFillColor(colors.HexColor("#3b82f6"))
            c.setLineWidth(1)
            c.line(60, 60, page_width - 60, 60)
            c.setFillColor(colors.HexColor("#64748b"))
            c.setFont("Helvetica", 8)
            c.drawString(
                60, 45,
                "Demo ticket — no actual payment processed. "
                "QR code contains only a verification token.",
            )
            c.drawRightString(
                page_width - 60, 45,
                f"Ticket {idx + 1} of {len(tickets)}",
            )

        c.save()
        buf.seek(0)
        return buf.read()

    def _get_verification_token(self, ticket: Ticket) -> str | None:
        """Retrieve the raw verification token for QR generation.

        In production, the raw token should be stored separately (e.g., in a
        secure vault) and retrieved here. For demo purposes, we use the ticket
        code as the token. The QR code only ever contains this token — never
        personal or payment data.
        """
        return ticket.ticket_code

    def save_pdf(self, booking_id: uuid.UUID, pdf_bytes: bytes) -> str:
        """Save PDF to disk and return the file path."""
        file_path = os.path.join(TICKETS_DIR, f"booking_{booking_id}.pdf")
        with open(file_path, "wb") as f:
            f.write(pdf_bytes)
        return file_path

    def get_ticket_by_token(self, verification_token: str) -> Ticket | None:
        """Look up a ticket by verifying the token against stored Argon2 hashes."""
        from app.core.security import verify_password

        tickets = self._get_all_tickets()
        for ticket in tickets:
            if verify_password(verification_token, ticket.verification_token_hash):
                return ticket
        return None

    def _get_all_tickets(self) -> list[Ticket]:
        """Fetch all tickets (for demo token lookup)."""
        return list(self.booking_repository.db.scalars(
            self.booking_repository.db.query(Ticket)
        ).all())

    def verify_ticket(self, verification_token: str) -> dict | None:
        """Verify a ticket token and return minimal public info.

        Returns None if the ticket is not found, cancelled, or invalid.
        Does not expose private attendee details.
        """
        ticket = self.get_ticket_by_token(verification_token)
        if ticket is None:
            return None

        if ticket.status != TicketStatus.ACTIVE.value:
            return None

        booking = self.booking_repository.get_booking(ticket.booking_id)
        if booking is None:
            return None

        if booking.status != BookingStatus.CONFIRMED.value:
            return None

        event = self.booking_repository.get_event(booking.event_id)
        if event is None:
            return None

        # Mask attendee name: first name + last initial only
        attendee_name = ticket.attendee_name
        if attendee_name:
            parts = attendee_name.split()
            if len(parts) > 1:
                attendee_name = f"{parts[0]} {parts[-1][0]}."
            else:
                attendee_name = parts[0]

        return {
            "ticket_code": ticket.ticket_code,
            "status": ticket.status,
            "event_name": event.name,
            "event_datetime": event.event_datetime.isoformat(),
            "venue": event.venue,
            "attendee_name": attendee_name,
        }