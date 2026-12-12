from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.booking import Booking


class Event(Base):
    """Ticketed event with capacity and fixed-precision pricing."""

    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("ticket_price >= 0", name="ticket_price_non_negative"),
        CheckConstraint("available_seats >= 0", name="available_seats_non_negative"),
        CheckConstraint("total_capacity >= 0", name="total_capacity_non_negative"),
        Index("ix_events_category_event_datetime", "category", "event_datetime"),
        Index("ix_events_city", "city"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    event_code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    venue: Mapped[str] = mapped_column(String(200), nullable=False)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    event_datetime: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    ticket_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    total_capacity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    available_seats: Mapped[int] = mapped_column(Integer, nullable=False)

    bookings: Mapped[list[Booking]] = relationship(
        back_populates="event",
        passive_deletes=True,
    )
