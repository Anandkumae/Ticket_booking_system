import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { extractApiErrorMessage } from "../api/client";
import { fetchEventById, updateEvent } from "../api/events";
import { AlertBanner } from "../components/AlertBanner";
import { EventForm } from "../components/EventForm";
import { Spinner } from "../components/Spinner";
import type { EventItem, EventPayload } from "../types/api";

export function UpdateEventPage() {
  const { eventId } = useParams<{ eventId: string }>();
  const navigate = useNavigate();

  const [event, setEvent] = useState<EventItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  useEffect(() => {
    if (!eventId) return;
    let active = true;
    setLoading(true);

    fetchEventById(eventId)
      .then((data) => {
        if (active) setEvent(data);
      })
      .catch((err) => {
        if (active) {
          setLoadError(extractApiErrorMessage(err, "Unable to load event."));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [eventId]);

  async function handleSubmit(payload: EventPayload) {
    if (!eventId) return;
    setSubmitError(null);
    setSubmitting(true);
    try {
      const updated = await updateEvent(eventId, payload);
      navigate("/admin", {
        state: {
          successMessage: `Event "${updated.name}" updated.`,
        },
      });
    } catch (err) {
      setSubmitError(extractApiErrorMessage(err, "Failed to update event."));
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return <Spinner label="Loading event for editing..." />;
  }

  if (loadError || !event) {
    return (
      <div className="space-y-4">
        <AlertBanner
          variant="error"
          message={loadError ?? "Event not found."}
        />
        <Link to="/admin" className="text-sm font-medium text-red-700 hover:underline">
          &larr; Back to Admin Dashboard
        </Link>
      </div>
    );
  }

  return (
    <section className="card card--raised mx-auto max-w-2xl p-6 sm:p-8">
      <h1 className="text-2xl font-bold text-slate-900">Update Event</h1>
      <p className="mt-1 text-sm text-slate-600">
        Editing <span className="font-semibold text-slate-900">{event.name}</span>{" "}
        ({event.event_code})
      </p>

      <div className="mt-6">
        <EventForm
          initialEvent={event}
          submitLabel="Save Changes"
          submitting={submitting}
          error={submitError}
          onSubmit={handleSubmit}
          onCancel={() => navigate("/admin")}
        />
      </div>
    </section>
  );
}
