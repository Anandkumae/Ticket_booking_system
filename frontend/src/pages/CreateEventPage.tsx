import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { extractApiErrorMessage } from "../api/client";
import { createEvent } from "../api/events";
import { EventForm } from "../components/EventForm";
import type { EventPayload } from "../types/api";

export function CreateEventPage() {
  const navigate = useNavigate();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(payload: EventPayload) {
    setError(null);
    setSubmitting(true);
    try {
      const created = await createEvent(payload);
      navigate("/admin", {
        state: {
          successMessage: `Event "${created.name}" (${created.event_code}) created.`,
        },
      });
    } catch (err) {
      setError(extractApiErrorMessage(err, "Failed to create event."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="card card--raised mx-auto max-w-2xl p-6 sm:p-8">
      <h1 className="text-2xl font-bold text-slate-900">Create New Event</h1>
      <p className="mt-1 text-sm text-slate-600">
        Publish a new ticketed event with unique code, pricing, and capacity.
      </p>

      <div className="mt-6">
        <EventForm
          submitLabel="Create Event"
          submitting={submitting}
          error={error}
          onSubmit={handleSubmit}
          onCancel={() => navigate("/admin")}
        />
      </div>
    </section>
  );
}
