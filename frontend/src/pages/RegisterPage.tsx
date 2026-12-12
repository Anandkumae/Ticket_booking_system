import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { extractApiErrorMessage } from "../api/client";
import { AlertBanner } from "../components/AlertBanner";
import { Button } from "../components/Button";
import { useAuth } from "../hooks/useAuth";

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (submitting) return;
    setError(null);

    if (!name.trim()) {
      setError("Name is required.");
      return;
    }
    if (password.length < 8 || !password.trim()) {
      setError("Password must be at least 8 characters.");
      return;
    }

    setSubmitting(true);
    try {
      await register({
        name: name.trim(),
        email: email.trim(),
        password,
      });
      navigate("/login", {
        state: {
          successMessage: "Account created successfully. Please sign in.",
        },
      });
    } catch (err) {
      setError(extractApiErrorMessage(err, "Registration failed."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="card card--raised mx-auto max-w-md p-6 sm:p-8">
      <h1 className="text-2xl font-bold text-slate-900">Create an Account</h1>
      <p className="mt-1 text-sm text-slate-600">
        Register to browse events, book tickets, and manage reservations.
      </p>

      <form onSubmit={handleSubmit} className="mt-6 space-y-4">
        {error ? <AlertBanner variant="error" message={error} /> : null}

        <div>
          <label className="label">
            Full Name
          </label>
          <input
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Alice Smith"
            className="input"
          />
        </div>

        <div>
          <label className="label">
            Email Address
          </label>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="alice@example.com"
            className="input"
          />
        </div>

        <div>
          <label className="label" htmlFor="register-password">
            Password (minimum 8 characters)
          </label>
          <div className="relative">
            <input id="register-password" type={showPassword ? "text" : "password"} required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" className="input pr-16" />
            <button type="button" className="absolute inset-y-0 right-0 px-3 text-xs font-semibold text-slate-600" aria-label={showPassword ? "Hide password" : "Show password"} onClick={() => setShowPassword((visible) => !visible)}>{showPassword ? "Hide" : "Show"}</button>
          </div>
        </div>

        <Button
          type="submit"
          loading={submitting}
          fullWidth
        >
          {submitting ? "Creating account..." : "Register"}
        </Button>
      </form>

      <p className="mt-5 text-center text-xs text-slate-600">
        Already have an account?{" "}
        <Link to="/login" className="font-medium text-red-700 hover:underline">
          Sign in
        </Link>
      </p>
    </section>
  );
}
