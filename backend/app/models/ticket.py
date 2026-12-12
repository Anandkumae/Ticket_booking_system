from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.booking import Booking


class TicketStatus(StrEnum):
    """Valid lifecycle statuses for an individual ticket."""

    ACTIVE = "active"
    CANCELLED = "cancelled"


class Ticket(Base):
    """An individual ticket belonging to a booking.

    Each ticket has a unique ticket code and a verification token hash.
    The QR code encodes only the verification token (never personal or
    payment data). Verification validates the token against this record.
    """

    __tablename__ = "tickets"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'cancelled')", name="ticket_status_valid"),
        Index("ix_tickets_booking_id_status", "booking_id", "status"),
        Index("ix_tickets_ticket_code", "ticket_code", unique=True),
        Index("ix_tickets_verification_token_hash", "verification_token_hash", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    ticket_code: Mapped[str] = mapped_column(String(50), nullable=False)
    booking_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    attendee_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    verification_token_hash: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=TicketStatus.ACTIVE.value,
        server_default=TicketStatus.ACTIVE.value,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    booking: Mapped[Booking] = relationship(back_populates="tickets_rel")