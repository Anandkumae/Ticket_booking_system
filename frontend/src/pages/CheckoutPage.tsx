import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { extractApiErrorMessage } from "../api/client";
import { fetchEventById } from "../api/events";
import { confirmBooking, startCheckout } from "../api/tickets";
import { AlertBanner } from "../components/AlertBanner";
import { Button } from "../components/Button";
import { Spinner } from "../components/Spinner";
import { useAuth } from "../hooks/useAuth";
import type { ConfirmBookingResponse, EventItem } from "../types/api";
import { formatCurrency, formatDateTime, isEventStarted } from "../utils/format";

type CheckoutStep = "summary" | "attendee" | "payment" | "confirmation";

const STEPS: { id: CheckoutStep; label: string }[] = [
  { id: "summary", label: "Tickets" },
  { id: "attendee", label: "Attendee" },
  { id: "payment", label: "Payment" },
  { id: "confirmation", label: "Done" },
];

const PAYMENT_METHODS = [
  { id: "upi_demo", label: "UPI Demo" },
  { id: "card_demo", label: "Card Demo" },
  { id: "netbanking_demo", label: "Net Banking Demo" },
];

export function CheckoutPage() {
  const { eventId } = useParams<{ eventId: string }>();
  const [searchParams] = useSearchParams();
  const { isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const requestedTickets = Number(searchParams.get("tickets") ?? "1");

  const [event, setEvent] = useState<EventItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [step, setStep] = useState<CheckoutStep>("summary");
  const [tickets, setTickets] = useState(
    Number.isInteger(requestedTickets) && requestedTickets > 0 ? String(requestedTickets) : "1"
  );
  const [attendeeName, setAttendeeName] = useState("");
  const [paymentMethod, setPaymentMethod] = useState("upi_demo");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [idempotencyKey, setIdempotencyKey] = useState<string | null>(null);
  const [booking, setBooking] = useState<ConfirmBookingResponse | null>(null);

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

  async function handleStartCheckout(eventSubmit: FormEvent<HTMLFormElement>) {
    eventSubmit.preventDefault();
    setError(null);
    const quantity = Number(tickets);
    if (!Number.isInteger(quantity) || quantity < 1) {
      setError("Please enter a whole number of tickets (at least 1).");
      return;
    }
    if (quantity > currentEvent.available_seats) {
      setError(`Only ${currentEvent.available_seats} seat(s) are available.`);
      return;
    }

    setSubmitting(true);
    try {
      const session = await startCheckout(currentEvent.id, { tickets: quantity });
      setIdempotencyKey(session.idempotency_key);
      setTickets(String(quantity));
      setStep("attendee");
    } catch (cause) {
      setError(extractApiErrorMessage(cause, "Unable to start checkout."));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleConfirmBooking(eventSubmit: FormEvent<HTMLFormElement>) {
    eventSubmit.preventDefault();
    setError(null);
    if (!idempotencyKey) {
      setError("Checkout session expired. Please start again.");
      return;
    }

    setSubmitting(true);
    try {
      const response = await confirmBooking(currentEvent.id, {
        idempotency_key: idempotencyKey,
        demo_payment_method: paymentMethod,
        tickets: Number(tickets),
        attendee_name: attendeeName.trim() || undefined,
      });
      setBooking(response);
      setStep("confirmation");
    } catch (cause) {
      setError(extractApiErrorMessage(cause, "Booking confirmation failed."));
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) return <Spinner label="Loading event details..." />;
  if (loadError || !event) {
    return (
      <div className="space-y-4">
        <AlertBanner variant="error" message={loadError ?? "Event not found."} />
        <Link to="/" className="text-sm font-medium text-red-700 hover:underline">Back to events</Link>
      </div>
    );
  }

  const currentEvent = event;
  const started = isEventStarted(currentEvent.event_datetime);
  const soldOut = currentEvent.available_seats <= 0;
  if (!isAuthenticated) {
    return (
      <div className="mx-auto max-w-lg space-y-4">
        <AlertBanner variant="info" message="Please sign in to reserve tickets for this event." />
        <Link to="/login" state={{ from: { pathname: `/events/${eventId}` } }} className="btn btn--primary btn--full">Sign in to book</Link>
      </div>
    );
  }
  if (started || soldOut) {
    return (
      <div className="mx-auto max-w-lg space-y-4">
        <AlertBanner variant={started ? "info" : "error"} message={started ? "This event has already started." : "This event is sold out."} />
        <Link to="/" className="text-sm font-medium text-red-700 hover:underline">Back to events</Link>
      </div>
    );
  }

  const quantity = Number(tickets);
  const subtotal = (Number(currentEvent.ticket_price) * (Number.isFinite(quantity) && quantity > 0 ? quantity : 0)).toFixed(2);
  const stepIndex = STEPS.findIndex((item) => item.id === step);

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex items-center justify-between border-b border-slate-200 pb-4">
        <Link to={`/events/${currentEvent.id}`} className="text-sm font-medium text-red-700 hover:underline">Back to event</Link>
        <p className="text-sm font-semibold text-slate-700">Secure checkout</p>
      </div>

      <ol className="grid grid-cols-4 gap-2" aria-label="Checkout progress">
        {STEPS.map((item, index) => (
          <li key={item.id} className={`border-t-2 pt-2 text-xs font-medium sm:text-sm ${index <= stepIndex ? "border-red-600 text-slate-900" : "border-slate-200 text-slate-500"}`}>
            <span className="mr-2 inline-flex h-5 w-5 items-center justify-center rounded-full bg-slate-100 text-[11px]">{index + 1}</span>{item.label}
          </li>
        ))}
      </ol>

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <section className="card card--raised p-5 sm:p-7">
          {step === "summary" && (
            <form onSubmit={handleStartCheckout} className="space-y-5">
              <div>
                <p className="text-xs font-semibold uppercase text-red-700">01 / Ticket selection</p>
                <h1 className="mt-1 text-2xl font-bold text-slate-900">Choose your tickets</h1>
              </div>
              {error ? <AlertBanner variant="error" message={error} /> : null}
              <div className="grid gap-3 border-y border-slate-200 py-4 sm:grid-cols-2">
                <div><p className="label">Event</p><p className="font-semibold text-slate-900">{currentEvent.name}</p></div>
                <div><p className="label">Date & time</p><p className="text-sm text-slate-700">{formatDateTime(currentEvent.event_datetime)}</p></div>
                <div><p className="label">Venue</p><p className="text-sm text-slate-700">{currentEvent.venue}{currentEvent.city ? `, ${currentEvent.city}` : ""}</p></div>
                <div><p className="label">Available</p><p className="text-sm text-slate-700">{currentEvent.available_seats} seats</p></div>
              </div>
              <label className="field block max-w-xs">
                <span className="label">Number of tickets</span>
                <input className="input" type="number" min="1" max={currentEvent.available_seats} step="1" value={tickets} onChange={(eventChange) => setTickets(eventChange.target.value)} />
              </label>
              <Button type="submit" loading={submitting}>Continue to attendee</Button>
            </form>
          )}

          {step === "attendee" && (
            <form onSubmit={(eventSubmit) => { eventSubmit.preventDefault(); setStep("payment"); }} className="space-y-5">
              <div><p className="text-xs font-semibold uppercase text-red-700">02 / Attendee</p><h1 className="mt-1 text-2xl font-bold text-slate-900">Who is attending?</h1></div>
              {error ? <AlertBanner variant="error" message={error} /> : null}
              <label className="field block max-w-lg">
                <span className="label">Attendee name</span>
                <input className="input" autoComplete="name" value={attendeeName} onChange={(eventChange) => setAttendeeName(eventChange.target.value)} placeholder="Name on the ticket" />
              </label>
              <div className="flex gap-3">
                <Button type="button" variant="outline" onClick={() => setStep("summary")}>Back</Button>
                <Button type="submit">Continue to payment</Button>
              </div>
            </form>
          )}

          {step === "payment" && (
            <form onSubmit={handleConfirmBooking} className="space-y-5">
              <div><p className="text-xs font-semibold uppercase text-red-700">03 / Payment</p><h1 className="mt-1 text-2xl font-bold text-slate-900">Demo payment</h1></div>
              <AlertBanner variant="info" message="Demo payment only. No actual money will be charged." />
              {error ? <AlertBanner variant="error" message={error} /> : null}
              <fieldset className="space-y-2">
                <legend className="label">Choose a demo payment method</legend>
                {PAYMENT_METHODS.map((method) => (
                  <label key={method.id} className={`flex cursor-pointer items-center gap-3 rounded-md border p-3 text-sm ${paymentMethod === method.id ? "border-red-600 bg-red-50" : "border-slate-200"}`}>
                    <input type="radio" name="paymentMethod" value={method.id} checked={paymentMethod === method.id} onChange={() => setPaymentMethod(method.id)} />
                    <span className="font-medium text-slate-800">{method.label}</span>
                  </label>
                ))}
              </fieldset>
              <p className="text-xs text-slate-500">This is a simulated payment system. No real payment credentials are collected or processed.</p>
              <div className="flex gap-3">
                <Button type="button" variant="outline" onClick={() => setStep("attendee")}>Back</Button>
                <Button type="submit" loading={submitting}>Confirm booking</Button>
              </div>
            </form>
          )}

          {step === "confirmation" && booking && (
            <div className="space-y-5">
              <div><p className="text-xs font-semibold uppercase text-emerald-700">04 / Confirmed</p><h1 className="mt-1 text-2xl font-bold text-slate-900">You are going.</h1></div>
              <AlertBanner variant="success" message="Your booking has been confirmed." />
              <dl className="grid gap-3 border-y border-slate-200 py-4 sm:grid-cols-2">
                <div><dt className="label">Booking reference</dt><dd className="font-mono font-semibold text-slate-900">{booking.booking_reference}</dd></div>
                <div><dt className="label">Ticket quantity</dt><dd className="font-semibold text-slate-900">{booking.tickets}</dd></div>
              </dl>
              <div className="flex flex-wrap gap-3">
                <Button type="button" variant="outline" onClick={() => navigate("/my-bookings")}>View my bookings</Button>
                <Button type="button" variant="ghost" onClick={() => navigate("/")}>Browse events</Button>
              </div>
            </div>
          )}
        </section>

        <aside className="card card--raised p-5 lg:sticky lg:top-24">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Order summary</p>
          <h2 className="mt-2 text-lg font-bold text-slate-900">{currentEvent.name}</h2>
          <p className="mt-1 text-sm text-slate-600">{formatDateTime(currentEvent.event_datetime)}</p>
          <div className="my-5 space-y-3 border-y border-slate-200 py-4 text-sm">
            <div className="flex justify-between gap-3"><span className="text-slate-600">Tickets</span><span className="font-medium text-slate-900">{Number.isInteger(quantity) && quantity > 0 ? quantity : 0}</span></div>
            <div className="flex justify-between gap-3"><span className="text-slate-600">Price each</span><span className="font-medium text-slate-900">{formatCurrency(currentEvent.ticket_price)}</span></div>
            <div className="flex justify-between gap-3 pt-2"><span className="font-semibold text-slate-900">Total</span><span className="text-lg font-bold text-slate-900">{formatCurrency(subtotal)}</span></div>
          </div>
          <p className="text-xs text-slate-500">Taxes and fees are included in the displayed ticket price.</p>
        </aside>
      </div>
    </div>
  );
}
