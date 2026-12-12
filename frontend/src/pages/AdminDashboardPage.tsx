import { useCallback, useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";

import { extractApiErrorMessage } from "../api/client";
import { addEventSeats, deleteEvent, searchEvents } from "../api/events";
import { AlertBanner } from "../components/AlertBanner";
import { EventBadge } from "../components/EventBadge";
import { Spinner } from "../components/Spinner";
import type { EventItem } from "../types/api";
import { formatCurrency, formatDateTime, isEventStarted } from "../utils/format";

interface AdminLocationState {
  successMessage?: string;
}

export function AdminDashboardPage() {
  const location = useLocation();
  const state = (location.state as AdminLocationState | null) ?? null;

  const [events, setEvents] = useState<EventItem[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(
    state?.successMessage ?? null
  );
  const [seatInputs, setSeatInputs] = useState<Record<string, string>>({});
  const [busyEventId, setBusyEventId] = useState<string | null>(null);

  const loadEvents = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await searchEvents({
        include_past: true,
        page,
        page_size: 10,
      });
      setEvents(res.items);
      setTotalPages(res.total_pages);
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to load events."));
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    loadEvents();
  }, [loadEvents]);

  async function handleAddSeats(eventId: string) {
    if (busyEventId) return;
    setError(null);
    setFeedback(null);

    const raw = seatInputs[eventId] ?? "10";
    const parsedSeats = Number(raw);
    if (!Number.isInteger(parsedSeats) || parsedSeats < 1) {
      setError("Seats to add must be a positive integer.");
      return;
    }

    setBusyEventId(eventId);
    try {
      const updated = await addEventSeats(eventId, { seats: parsedSeats });
      setFeedback(
        `Added ${parsedSeats} seat(s) to "${updated.name}". Available seats: ${updated.available_seats}.`
      );
      setSeatInputs((prev) => ({ ...prev, [eventId]: "" }));
      await loadEvents();
    } catch (err) {
      setError(extractApiErrorMessage(err, "Failed to add seats."));
    } finally {
      setBusyEventId(null);
    }
  }

  async function handleDelete(event: EventItem) {
    if (busyEventId) return;
    setError(null);
    setFeedback(null);

    setBusyEventId(event.id);
    try {
      await deleteEvent(event.id);
      setFeedback(`Deleted event "${event.name}".`);
      await loadEvents();
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to delete event."));
    } finally {
      setBusyEventId(null);
    }
  }

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 sm:text-3xl">
            Admin Event Management
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Create, update, add seats to, or delete events. All permissions are
            enforced server-side.
          </p>
        </div>

        <Link
          to="/admin/events/new"
          className="btn btn--primary"
        >
          + Create Event
        </Link>
      </div>

      {feedback ? <AlertBanner variant="success" message={feedback} /> : null}
      {error ? <AlertBanner variant="error" message={error} /> : null}

      {loading ? (
        <Spinner label="Loading event catalog..." />
      ) : events.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-600">
          No events found. Create your first event to get started.
        </div>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
          <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wider text-slate-600">
              <tr>
                <th className="px-4 py-3">Event</th>
                <th className="px-4 py-3">Schedule</th>
                <th className="px-4 py-3">Price</th>
                <th className="px-4 py-3">Seats</th>
                <th className="px-4 py-3">Add Seats</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {events.map((event) => {
                const isBusy = busyEventId === event.id;
                const started = isEventStarted(event.event_datetime);
                return (
                  <tr key={event.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3.5">
                      <p className="font-semibold text-slate-900">{event.name}</p>
                      <p className="text-xs text-slate-600">
                        {event.event_code} &bull; {event.category} &bull;{" "}
                        {event.venue}
                      </p>
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-700">
                      {formatDateTime(event.event_datetime)}
                    </td>
                    <td className="px-4 py-3.5 font-medium text-slate-900">
                      {formatCurrency(event.ticket_price)}
                    </td>
                    <td className="px-4 py-3.5">
                      <EventBadge variant={started ? "past" : event.available_seats <= 0 ? "sold-out" : "available"}>
                        {started ? "Past" : event.available_seats <= 0 ? "Sold out" : `${event.available_seats} available`}
                      </EventBadge>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2">
                        <input
                          type="number"
                          min={1}
                          step={1}
                          value={seatInputs[event.id] ?? ""}
                          onChange={(e) =>
                            setSeatInputs((prev) => ({
                              ...prev,
                              [event.id]: e.target.value,
                            }))
                          }
                          placeholder="10"
                          className="input w-24"
                        />
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => handleAddSeats(event.id)}
                          className="btn btn--secondary btn--sm"
                        >
                          Add
                        </button>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <div className="flex justify-end gap-2">
                        <Link
                          to={`/admin/events/${event.id}/edit`}
                          className="btn btn--outline btn--sm"
                        >
                          Edit
                        </Link>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => handleDelete(event)}
                          className="btn btn--danger btn--sm"
                        >
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {totalPages > 1 ? (
        <div className="flex items-center justify-center gap-3">
          <button
            type="button"
            disabled={page <= 1 || loading}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="btn btn--outline btn--sm"
          >
            Previous
          </button>
          <span className="text-xs text-slate-600">
            Page {page} of {totalPages}
          </span>
          <button
            type="button"
            disabled={page >= totalPages || loading}
            onClick={() => setPage((p) => p + 1)}
            className="btn btn--outline btn--sm"
          >
            Next
          </button>
        </div>
      ) : null}
    </section>
  );
}
