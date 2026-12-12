# Frontend–Backend Integration & Critical Thinking

This document explains how the React SPA integrates with the FastAPI backend (`Phase 9`), the five end-to-end user journeys, and the architectural rationale for handling CORS, timeouts, expired sessions, stale inventory, and duplicate submissions.

---

## 1. Integration Architecture

- **Centralized Axios Client (`frontend/src/api/client.ts`):**
  - Uses `VITE_API_BASE_URL` (`http://localhost:8000/api` in development) so environment switches require zero code changes.
  - **Request Interceptor:** Reads `tbs_access_token` from `localStorage` and attaches `Authorization: Bearer <token>`.
  - **Response Interceptor:** Detects `401 Unauthorized` on authenticated API requests (excluding `/auth/login` and `/auth/register`) and triggers `AuthProvider`'s session-expiry handler, clearing stale credentials and redirecting protected views to `/login` with `"Your session has expired. Please sign in again."`
  - **Error Normalization (`extractApiErrorMessage`):** Maps timeouts (`ECONNABORTED`), network outages, FastAPI `detail` strings/arrays, and HTTP status codes (`401`, `403`, `404`, `409`, `422`, `5xx`) into user-friendly banner messages.

---

## 2. Critical Thinking Answers

### What Is CORS?
Cross-Origin Resource Sharing (CORS) is a browser security mechanism that blocks JavaScript on one origin (`http://localhost:5173`) from reading responses from another origin (`http://localhost:8000`) unless the server explicitly permits it via `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers` (including `Authorization` in preflight `OPTIONS` responses). FastAPI's `CORSMiddleware` is configured via `CORS_ORIGINS` from environment settings rather than hardcoded or set to `*` with credentials.

### What Happens When a Frontend Request Times Out?
Axios configures `timeout: 10000` (10 seconds). If the server does not respond within 10s, Axios aborts the request with `ECONNABORTED`, our `finally` block re-enables the UI button, and `extractApiErrorMessage` shows `"Request timed out. Please check your connection and try again."` Because a timeout leaves it unknown whether the server completed a mutation, users should refresh state (e.g., My Bookings or Event Details) before retrying, while backend atomic checks prevent double-cancellation or overselling.

### How Should Duplicate Submissions Be Handled?
- **Frontend:** Every mutation handler checks `if (submitting) return;` and disables its submit/action button (`disabled={submitting}` / `disabled={cancellingId === booking.id}`) while the request is in flight.
- **Backend:** Atomic conditional SQL `UPDATE`s (`WHERE available_seats >= :tickets` for booking; `WHERE status = 'confirmed'` for cancellation) and unique DB constraints (`uq_users_email`, `uq_events_event_code`) guarantee that even concurrent or retried network requests never corrupt state or double-restore seats.

### What If the Backend Returns `401`?
`401 Unauthorized` means authentication credentials are missing, malformed, forged, or expired. On login (`POST /api/auth/login`), the UI displays `"Invalid email or password"`. On any authenticated request, the Axios response interceptor triggers `handleSessionExpired()`, removes the invalid token, clears `user`, and redirects protected routes to `/login`.

### How Do We Handle Expired Tokens?
1. On initial app load, if a token exists in `localStorage`, `AuthProvider` calls `GET /api/auth/me`. If expired (`401`), the token is cleared immediately.
2. Mid-session, if a token expires between page load and an API call (e.g., clicking "Confirm Booking"), the Axios response interceptor catches the `401`, clears the token, sets `sessionMessage`, and `ProtectedRoute`/`AdminRoute` (or user re-login) guides the user back to `/login`.

### What If the Frontend Displays Stale Inventory?
Between loading `EventDetailsPage` and clicking "Confirm Booking", another user may purchase the remaining seats. If the client submits based on stale UI state, FastAPI's atomic `UPDATE ... WHERE available_seats >= :tickets` returns `409 Conflict`, `EventDetailsPage` displays the error banner, and immediately re-fetches `GET /api/events/{id}` to sync the displayed `available_seats`.

### Why Must the Server Remain the Source of Truth?
Frontend state, TypeScript types, disabled buttons, and React Router guards (`ProtectedRoute`, `AdminRoute`) exist purely for user experience—they live in an untrusted browser and can be modified or bypassed via DevTools or `curl`. Only the FastAPI backend and PostgreSQL can enforce JWT verification, RBAC permissions, pricing calculations, event start deadlines, and atomic inventory guarantees.
