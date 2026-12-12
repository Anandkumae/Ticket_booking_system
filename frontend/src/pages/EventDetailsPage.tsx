import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { extractApiErrorMessage } from "../api/client";
import { fetchEventById } from "../api/events";
import { AlertBanner } from "../components/AlertBanner";
import { Button } from "../components/Button";
import { EventBadge } from "../components/EventBadge";
import { EventPoster } from "../components/EventPoster";
import { PriceTag } from "../components/PriceTag";
import { Spinner } from "../components/Spinner";
import { useAuth } from "../hooks/useAuth";
import type { EventItem } from "../types/api";
import { getEventPosterUrl } from "../utils/eventPoster";
import { formatDateTime, isEventStarted } from "../utils/format";

export function EventDetailsPage() {
  const { eventId } = useParams<{ eventId: string }>();
  const { isAuthenticated } = useAuth();
  const [event, setEvent] = useState<EventItem | null>(null);
  const [tickets, setTickets] = useState("1");
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const loadEvent = useCallback(async () => {
    if (!eventId) return;
    try {
      setEvent(await fetchEventById(eventId));
    } catch (cause) {
      setLoadError(extractApiErrorMessage(cause, "Unable to load event."));
    } finally {
      setLoading(false);
    }
  }, [eventId]);

  useEffect(() => {
    void loadEvent();
  }, [loadEvent]);

  if (loading) return <Spinner label="Loading event details..." />;
  if (loadError || !event) {
    return (
      <div className="space-y-4">
        <AlertBanner variant="error" message={loadError ?? "Event not found."} />
        <Link to="/" className="text-sm font-medium text-red-700 hover:underline">Back to events</Link>
      </div>
    );
  }

  const started = isEventStarted(event.event_datetime);
  const soldOut = event.available_seats <= 0;
  const ticketCount = Number(tickets);
  const safeTicketCount = Number.isInteger(ticketCount) && ticketCount > 0
    ? Math.min(ticketCount, Math.max(event.available_seats, 1))
    : 1;
  const checkoutUrl = `/checkout/${event.id}?tickets=${safeTicketCount}`;

  return (
    <div className="space-y-5">
      <Link to="/" className="text-sm font-medium text-red-700 hover:underline">&larr; All events</Link>
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
        <article className="min-w-0 space-y-6">
          <EventPoster imageUrl={getEventPosterUrl(event.category)} alt={`${event.category} event`} height="340px" tag={<EventBadge variant="category">{event.category}</EventBadge>}>
            <span className="px-6 text-center text-2xl font-bold text-slate-700">{event.name}</span>
          </EventPoster>
          <div className="space-y-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="font-mono text-xs text-slate-500">{event.event_code}</p>
                <h1 className="mt-1 text-3xl font-bold text-slate-900">{event.name}</h1>
              </div>
              <EventBadge variant={started ? "past" : soldOut ? "sold-out" : "available"}>
                {started ? "Event started" : soldOut ? "Sold out" : `${event.available_seats} seats available`}
              </EventBadge>
            </div>
            <dl className="grid gap-4 border-y border-slate-200 py-5 sm:grid-cols-2">
              <div><dt className="label">Date & time</dt><dd className="text-sm font-medium text-slate-800">{formatDateTime(event.event_datetime)}</dd></div>
              <div><dt className="label">Venue</dt><dd className="text-sm font-medium text-slate-800">{event.venue}</dd></div>
              <div><dt className="label">City</dt><dd className="text-sm font-medium text-slate-800">{event.city ?? "Not specified"}</dd></div>
              <div><dt className="label">Event code</dt><dd className="font-mono text-sm text-slate-700">{event.event_code}</dd></div>
              {event.total_capacity != null ? <div><dt className="label">Total capacity</dt><dd className="text-sm font-medium text-slate-800">{event.total_capacity}</dd></div> : null}
            </dl>
            {event.description ? <div><h2 className="text-lg font-bold text-slate-900">About this event</h2><p className="mt-2 whitespace-pre-line text-sm leading-6 text-slate-700">{event.description}</p></div> : null}
          </div>
        </article>

        <aside className="card card--raised p-5 sm:p-6 lg:sticky lg:top-24">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Tickets</p>
          <div className="mt-2 flex items-baseline gap-2"><PriceTag amount={event.ticket_price} /><span className="text-sm text-slate-500">per ticket</span></div>
          <div className="my-5 border-y border-slate-200 py-4">
            {started ? <AlertBanner variant="info" message="This event has already started and can no longer be booked." /> : soldOut ? <AlertBanner variant="error" message="This event is sold out." /> : (
              <>
                <label className="label" htmlFor="ticket-quantity">Quantity</label>
                <input id="ticket-quantity" className="input" type="number" min="1" max={event.available_seats} step="1" value={tickets} onChange={(change) => setTickets(change.target.value)} />
                <p className="mt-2 text-xs text-slate-500">{event.available_seats} seats remaining</p>
              </>
            )}
          </div>
          {!isAuthenticated && !started && !soldOut ? (
            <Link to="/login" state={{ from: { pathname: `/events/${event.id}` } }} className="btn btn--primary btn--full">Sign in to book</Link>
          ) : isAuthenticated && !started && !soldOut ? (
            <Link to={checkoutUrl} className="btn btn--primary btn--full">Book tickets</Link>
          ) : (
            <Button fullWidth disabled>{started ? "Event started" : "Sold Out"}</Button>
          )}
          <p className="mt-3 text-center text-xs text-slate-500">Secure checkout. No payment is taken until confirmation.</p>
        </aside>
      </div>
    </div>
  );
}
