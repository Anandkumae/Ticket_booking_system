import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { cancelBooking, fetchMyBookings } from "../api/bookings";
import { extractApiErrorMessage } from "../api/client";
import { AlertBanner } from "../components/AlertBanner";
import { Button } from "../components/Button";
import { EventBadge } from "../components/EventBadge";
import { EventPoster } from "../components/EventPoster";
import { PriceTag } from "../components/PriceTag";
import { Spinner } from "../components/Spinner";
import type { BookingDetail } from "../types/api";
import { getEventPosterUrl } from "../utils/eventPoster";
import {
  formatDateTime,
  isEventStarted,
} from "../utils/format";

export function MyBookingsPage() {
  const [bookings, setBookings] = useState<BookingDetail[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [cancellingId, setCancellingId] = useState<string | null>(null);

  const loadBookings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchMyBookings(page, 10);
      setBookings(res.items);
      setTotalPages(res.total_pages);
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to load your bookings."));
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    loadBookings();
  }, [loadBookings]);

  async function handleCancel(bookingId: string) {
    if (cancellingId) return;
    if (!window.confirm("Cancel this booking? The tickets will no longer be valid.")) return;
    setError(null);
    setFeedback(null);
    setCancellingId(bookingId);

    try {
      await cancelBooking(bookingId);
      setFeedback("Booking cancelled and seats restored.");
      await loadBookings();
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to cancel booking."));
    } finally {
      setCancellingId(null);
    }
  }

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 sm:text-3xl">
            My Bookings
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Review your reservations and cancel eligible confirmed bookings
            before event start.
          </p>
        </div>
        <Link
          to="/"
          className="btn btn--outline btn--sm"
        >
          Browse Events
        </Link>
      </div>

      {feedback ? <AlertBanner variant="success" message={feedback} /> : null}
      {error ? <AlertBanner variant="error" message={error} /> : null}

      {loading ? (
        <Spinner label="Loading your bookings..." />
      ) : bookings.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-600">
          You have not booked any tickets yet.
        </div>
      ) : (
        <div className="space-y-4">
          {bookings.map((booking) => {
            const started = isEventStarted(booking.event.event_datetime);
            const isConfirmed = booking.status === "confirmed";
            const canCancel = isConfirmed && !started;

            return (
              <article key={booking.id} className="flex flex-col gap-4 rounded-lg border border-slate-200 bg-white p-4 shadow-sm sm:flex-row">
                <EventPoster className="w-full shrink-0 rounded-md sm:w-40" height="128px" imageUrl={getEventPosterUrl(booking.event.category)} alt={`${booking.event.category} event`}>
                  <span className="px-2 text-center text-xs font-semibold">{booking.event.name}</span>
                </EventPoster>
                <div className="min-w-0 flex-1 space-y-2">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <Link
                      to={`/events/${booking.event.id}`}
                      className="text-lg font-semibold text-slate-900 hover:text-red-700"
                    >
                      {booking.event.name}
                    </Link>
                    <EventBadge variant={isConfirmed ? "available" : "past"}>{booking.status}</EventBadge>
                    <EventBadge variant="category">{booking.event.category}</EventBadge>
                  </div>

                  <p className="text-sm text-slate-600">
                    {booking.event.venue} &bull;{" "}
                    {formatDateTime(booking.event.event_datetime)}
                  </p>
                  <p className="text-xs text-slate-500">
                    {booking.tickets} ticket(s) &bull; Total:{" "}
                    <PriceTag amount={booking.total_price} size="small" />{" "}
                    &bull; Booked on {formatDateTime(booking.booked_at)}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2 sm:ml-auto sm:justify-end">
                  {canCancel ? (
                    <Button
                      type="button"
                      disabled={cancellingId === booking.id}
                      onClick={() => handleCancel(booking.id)}
                      variant="danger"
                      size="sm"
                    >
                      {cancellingId === booking.id
                        ? "Cancelling..."
                        : "Cancel Booking"}
                    </Button>
                  ) : isConfirmed && started ? (
                    <span className="text-xs font-medium text-amber-700">
                      Event started
                    </span>
                  ) : null}
                </div>
              </article>
            );
          })}
        </div>
      )}

      {totalPages > 1 ? (
        <div className="flex items-center justify-center gap-3">
          <button
            type="button"
            disabled={page <= 1 || loading}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="rounded-lg border border-slate-700 px-3.5 py-1.5 text-sm text-slate-200 disabled:opacity-40"
          >
            Previous
          </button>
          <span className="text-xs text-slate-400">
            Page {page} of {totalPages}
          </span>
          <button
            type="button"
            disabled={page >= totalPages || loading}
            onClick={() => setPage((p) => p + 1)}
            className="rounded-lg border border-slate-700 px-3.5 py-1.5 text-sm text-slate-200 disabled:opacity-40"
          >
            Next
          </button>
        </div>
      ) : null}
    </section>
  );
}
