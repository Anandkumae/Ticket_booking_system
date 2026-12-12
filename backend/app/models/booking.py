from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.event import Event
    from app.models.ticket import Ticket
    from app.models.user import User


class BookingStatus(StrEnum):
    """Valid lifecycle statuses for a ticket booking."""

    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class PaymentStatus(StrEnum):
    """Simulated payment status values (demo only — no real money is processed)."""

    PENDING = "pending"
    DEMO_SUCCESS = "demo_success"
    DEMO_FAILED = "demo_failed"


class Booking(Base):
    """Ticket reservation linking one user to one event.

    A booking is created only after the simulated payment succeeds.
    It holds an idempotency key so repeated confirmation requests cannot
    create duplicate bookings or tickets.
    """

    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("tickets > 0", name="tickets_positive"),
        CheckConstraint("total_price >= 0", name="total_price_non_negative"),
        CheckConstraint("status IN ('confirmed', 'cancelled')", name="status_valid"),
        CheckConstraint(
            "payment_status IN ('pending', 'demo_success', 'demo_failed')",
            name="payment_status_valid",
        ),
        Index("ix_bookings_user_id_booked_at", "user_id", "booked_at"),
        Index("ix_bookings_event_id_status", "event_id", "status"),
        Index("ix_bookings_booking_reference", "booking_reference", unique=True),
        Index("ix_bookings_idempotency_key", "idempotency_key", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    event_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("events.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    tickets: Mapped[int] = mapped_column(Integer, nullable=False)
    total_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    booked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=BookingStatus.CONFIRMED.value,
        server_default=BookingStatus.CONFIRMED.value,
    )
    booking_reference: Mapped[str | None] = mapped_column(
        String(20), nullable=True, unique=True
    )
    payment_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=PaymentStatus.PENDING.value,
        server_default=PaymentStatus.PENDING.value,
    )
    demo_payment_method: Mapped[str | None] = mapped_column(String(50), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(
        String(255), nullable=True, unique=True
    )

    user: Mapped[User] = relationship(back_populates="bookings")
    event: Mapped[Event] = relationship(back_populates="bookings")
    tickets_rel: Mapped[list["Ticket"]] = relationship(
        back_populates="booking",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
