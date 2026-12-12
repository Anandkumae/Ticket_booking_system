import { useCallback, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { verifyTicket } from "../api/tickets";
import { extractApiErrorMessage } from "../api/client";
import { AlertBanner } from "../components/AlertBanner";
import { Spinner } from "../components/Spinner";
import type { TicketVerifyResponse } from "../types/api";
import { formatDateTime } from "../utils/format";

export function TicketVerificationPage() {
  const [token, setToken] = useState("");
  const [verifying, setVerifying] = useState(false);
  const [result, setResult] = useState<TicketVerifyResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = useCallback(
    async (e: FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      setError(null);
      setResult(null);
      setVerifying(true);
      try {
        const data = await verifyTicket(token);
        setResult(data);
      } catch (err) {
        setError(extractApiErrorMessage(err, "Verification failed."));
      } finally {
        setVerifying(false);
      }
    },
    [token]
  );

  if (verifying && !result) return <Spinner label="Verifying..." />;

  return (
    <div className="max-w-md mx-auto space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Verify Ticket</h1>
      <p className="text-sm text-slate-600">
        Enter the verification token from your ticket QR code.
      </p>

      {error ? <AlertBanner variant="error" message={error} /> : null}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="mb-1.5 block text-xs font-medium text-slate-700">
            Verification Token
          </label>
          <input
            type="text"
            required
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="TKT-XXXXXXXX"
            className="input"
          />
        </div>

        <button
          type="submit"
          disabled={verifying}
          className="btn btn--primary btn--full"
        >
          {verifying ? "Verifying..." : "Verify Ticket"}
        </button>
      </form>

      {result && (
        <section className="card card--raised space-y-3 p-6">
          <h2 className="mb-4 text-lg font-semibold text-slate-900">
            {result.status === "active" ? "Ticket Valid" : "Ticket Invalid"}
          </h2>
          <p className="text-sm text-slate-700">
            <span className="font-bold">Event:</span> {result.event_name}
          </p>
          <p className="text-sm text-slate-700">
            <span className="font-bold">Date:</span> {formatDateTime(result.event_datetime)}
          </p>
          <p className="text-sm text-slate-700">
            <span className="font-bold">Venue:</span> {result.venue}
          </p>
          <p className="text-sm text-slate-700">
            <span className="font-bold">Ticket:</span> {result.ticket_code}
          </p>
          {result.attendee_name && (
            <p className="text-sm text-slate-300">
              <span className="font-bold">Attendee:</span> {result.attendee_name}
            </p>
          )}
          <p className="text-sm">
            <span
              className={`font-semibold ${
                result.status === "active" ? "text-emerald-700" : "text-rose-700"
              }`}
            >
              Status: {result.status}
            </span>
          </p>
        </section>
      )}

      <Link to="/" className="text-sm font-medium text-red-700 hover:underline">
        &larr; Back to events
      </Link>
    </div>
  );
}