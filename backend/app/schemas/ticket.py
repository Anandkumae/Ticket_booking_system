from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class TicketVerifyResponse(BaseModel):
    """Minimal public verification response — no sensitive data exposed."""

    ticket_code: str
    status: str
    event_name: str
    event_datetime: datetime
    venue: str
    attendee_name: str | None = None


class TicketDownloadResponse(BaseModel):
    """Metadata returned alongside a PDF download."""

    booking_id: uuid.UUID
    booking_reference: str
    event_name: str
    ticket_count: int
    total_price: Decimal
    download_url: str