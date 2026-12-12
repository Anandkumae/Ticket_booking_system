import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { extractApiErrorMessage } from "../api/client";
import { AlertBanner } from "../components/AlertBanner";
import { Button } from "../components/Button";
import { useAuth } from "../hooks/useAuth";

interface LoginLocationState {
  from?: { pathname: string };
  successMessage?: string;
}

export function LoginPage() {
  const { login, sessionMessage, clearSessionMessage } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const state = (location.state as LoginLocationState | null) ?? null;

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (submitting) return;
    setError(null);
    clearSessionMessage();
    setSubmitting(true);

    try {
      await login({ email: email.trim(), password });
      const destination = state?.from?.pathname ?? "/";
      navigate(destination, { replace: true });
    } catch (err) {
      setError(extractApiErrorMessage(err, "Invalid email or password."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="card card--raised mx-auto max-w-md p-6 sm:p-8">
      <h1 className="text-2xl font-bold text-slate-900">Sign In</h1>
      <p className="mt-1 text-sm text-slate-600">
        Sign in to book tickets or manage your bookings.
      </p>

      <form onSubmit={handleSubmit} className="mt-6 space-y-4">
        {sessionMessage ? (
          <AlertBanner variant="info" message={sessionMessage} />
        ) : null}
        {state?.successMessage ? (
          <AlertBanner variant="success" message={state.successMessage} />
        ) : null}
        {error ? <AlertBanner variant="error" message={error} /> : null}

        <div>
          <label className="label">
            Email Address
          </label>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            className="input"
          />
        </div>

        <div>
          <label className="label" htmlFor="login-password">
            Password
          </label>
          <div className="relative">
            <input id="login-password" type={showPassword ? "text" : "password"} required value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" className="input pr-16" />
            <button type="button" className="absolute inset-y-0 right-0 px-3 text-xs font-semibold text-slate-600" aria-label={showPassword ? "Hide password" : "Show password"} onClick={() => setShowPassword((visible) => !visible)}>{showPassword ? "Hide" : "Show"}</button>
          </div>
        </div>

        <Button
          type="submit"
          loading={submitting}
          fullWidth
        >
          {submitting ? "Signing in..." : "Login"}
        </Button>
      </form>

      <p className="mt-5 text-center text-xs text-slate-600">
        Need an account?{" "}
        <Link
          to="/register"
          className="font-medium text-red-700 hover:underline"
        >
          Register here
        </Link>
      </p>
    </section>
  );
}
