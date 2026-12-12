import { useState, type FormEvent } from "react";

import type { EventItem, EventPayload } from "../types/api";
import { toLocalDateTimeInputValue } from "../utils/format";
import { AlertBanner } from "./AlertBanner";

interface EventFormProps {
  initialEvent?: EventItem;
  submitLabel: string;
  submitting: boolean;
  error: string | null;
  onSubmit: (payload: EventPayload) => Promise<void>;
  onCancel: () => void;
}

export function EventForm({
  initialEvent,
  submitLabel,
  submitting,
  error,
  onSubmit,
  onCancel,
}: EventFormProps) {
  const [eventCode, setEventCode] = useState(initialEvent?.event_code ?? "");
  const [name, setName] = useState(initialEvent?.name ?? "");
  const [description, setDescription] = useState(initialEvent?.description ?? "");
  const [venue, setVenue] = useState(initialEvent?.venue ?? "");
  const [city, setCity] = useState(initialEvent?.city ?? "");
  const [category, setCategory] = useState(initialEvent?.category ?? "");
  const [eventDatetime, setEventDatetime] = useState(
    initialEvent ? toLocalDateTimeInputValue(initialEvent.event_datetime) : ""
  );
  const [ticketPrice, setTicketPrice] = useState(
    initialEvent ? String(initialEvent.ticket_price) : "0.00"
  );
  const [availableSeats, setAvailableSeats] = useState(
    initialEvent ? String(initialEvent.available_seats) : "100"
  );
  const [validationError, setValidationError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setValidationError(null);

    if (
      !eventCode.trim() ||
      !name.trim() ||
      !venue.trim() ||
      !category.trim() ||
      !eventDatetime
    ) {
      setValidationError("All fields are required.");
      return;
    }

    const parsedDate = new Date(eventDatetime);
    if (Number.isNaN(parsedDate.getTime())) {
      setValidationError("Please provide a valid date and time.");
      return;
    }

    const parsedPrice = Number(ticketPrice);
    if (Number.isNaN(parsedPrice) || parsedPrice < 0) {
      setValidationError("Ticket price must be 0 or greater.");
      return;
    }

    const parsedSeats = Number(availableSeats);
    if (!Number.isInteger(parsedSeats) || parsedSeats < 0) {
      setValidationError("Available seats must be a non-negative integer.");
      return;
    }

    await onSubmit({
      event_code: eventCode.trim(),
      name: name.trim(),
      description: description.trim() || undefined,
      venue: venue.trim(),
      city: city.trim() || undefined,
      category: category.trim(),
      event_datetime: parsedDate.toISOString(),
      ticket_price: parsedPrice.toFixed(2),
      available_seats: parsedSeats,
    });
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      {validationError ? (
        <AlertBanner variant="error" message={validationError} />
      ) : null}
      {error ? <AlertBanner variant="error" message={error} /> : null}

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="label">
            Event Code
          </label>
          <input
            type="text"
            required
            value={eventCode}
            onChange={(e) => setEventCode(e.target.value)}
            placeholder="EVT-2026-01"
            className="input"
          />
        </div>

        <div>
          <label className="label">
            Category
          </label>
          <input
            type="text"
            required
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            placeholder="Music, Conference, Sports"
            className="input"
          />
        </div>
      </div>

      <div>
        <label className="label">
          Event Name
        </label>
        <input
          type="text"
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Summer Jazz Festival"
          className="input"
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="label">
            Description
          </label>
          <textarea
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="A brief description of the event..."
            className="textarea"
          />
        </div>

        <div>
          <label className="label">
            City
          </label>
          <input
            type="text"
            value={city}
            onChange={(e) => setCity(e.target.value)}
            placeholder="Mumbai"
            className="input"
          />
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="label">
            Venue
          </label>
          <input
            type="text"
            required
            value={venue}
            onChange={(e) => setVenue(e.target.value)}
            placeholder="Grand Arena"
            className="input"
          />
        </div>

        <div>
          <label className="label">
            Event Date &amp; Time
          </label>
          <input
            type="datetime-local"
            required
            value={eventDatetime}
            onChange={(e) => setEventDatetime(e.target.value)}
            className="input"
          />
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="label">
            Ticket Price (INR)
          </label>
          <input
            type="number"
            min="0"
            step="0.01"
            required
            value={ticketPrice}
            onChange={(e) => setTicketPrice(e.target.value)}
            className="input"
          />
        </div>

        <div>
          <label className="label">
            Available Seats
          </label>
          <input
            type="number"
            min="0"
            step="1"
            required
            value={availableSeats}
            onChange={(e) => setAvailableSeats(e.target.value)}
            className="input"
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-end gap-3 pt-2">
        <button
          type="button"
          onClick={onCancel}
          disabled={submitting}
          className="btn btn--outline"
        >
          Cancel
        </button>
        <button
          type="submit"
          disabled={submitting}
          className="btn btn--primary"
        >
          {submitting ? "Saving..." : submitLabel}
        </button>
      </div>
    </form>
  );
}
