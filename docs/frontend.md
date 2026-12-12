# React Frontend Architecture & Design Decisions

This document explains the Phase 8 React + TypeScript + Tailwind CSS frontend structure, API contract alignment, and critical thinking answers.

---

## 1. Architecture & Page Map

- **Types (`src/types/api.ts`):** Strict TypeScript interfaces aligned with FastAPI request/response schemas (`User`, `EventItem`, `Booking`, `BookingDetail`, `PaginatedEventsResponse`, `PaginatedBookingsResponse`).
- **API Layer (`src/api/`):**
  - `client.ts`: Axios instance with base URL (`VITE_API_BASE_URL=http://localhost:8000/api`), Bearer token request interceptor, and FastAPI error parser (`extractApiErrorMessage`).
  - `auth.ts`, `events.ts`, `bookings.ts`: Typed endpoint wrappers.
- **Auth State (`src/context/AuthContext.tsx`, `src/hooks/useAuth.ts`):**
  - Stores only cross-cutting authentication state (`user`, `token`, `isAuthenticated`, `isAdmin`, `login`, `register`, `logout`), validating stored tokens against `GET /api/auth/me` on startup.
- **Reusable Components (`src/components/`):**
  - `Layout`, `EventCard`, `EventForm`, `AlertBanner`, `Spinner`, `ProtectedRoute`, `AdminRoute`.
- **Pages (`src/pages/`):**
  1. `RegisterPage` (`/register`)
  2. `LoginPage` (`/login`)
  3. `EventsDashboardPage` (`/`) — upcoming events, multi-filter search, pagination
  4. `EventDetailsPage` (`/events/:eventId`) — event details, ticket selection, disabled state for sold-out/started events
  5. `MyBookingsPage` (`/my-bookings`) — user reservations and cancellation
  6. `AdminDashboardPage` (`/admin`) — event catalog table, seat additions, delete
  7. `CreateEventPage` (`/admin/events/new`)
  8. `UpdateEventPage` (`/admin/events/:eventId/edit`)

---

## 2. Critical Thinking Answers

### Why Use React Components?
Components split the UI into independent, reusable building blocks (such as `EventCard`, `EventForm`, `AlertBanner`, `Spinner`, and `Layout`) with clear props and isolated state, avoiding duplicated markup/logic and simplifying maintenance.

### Why Use TypeScript?
TypeScript catches contract mismatches (renamed API fields, missing parameters, invalid status literals, null/undefined errors) at compile time before code runs in the browser, improving IDE refactoring and self-documenting every API call.

### What Is Prop Drilling?
Prop drilling is passing data and callbacks through intermediate components that do not directly use them simply to reach deeply nested children, coupling component signatures unnecessarily.

### When Should Context API Be Used?
Context API is suited for low-frequency, genuinely cross-cutting state needed across unrelated parts of the component tree—here, `AuthContext` (`user`, `isAuthenticated`, `isAdmin`, `login`, `logout`). Putting rapidly changing page inputs or form drafts into Context causes unnecessary re-renders and blurs ownership.

### What Is the Difference Between Local and Global State?
- **Local state (`useState`):** Belongs to one page or component (search filters, ticket quantity input, form errors, loading flags) and resets cleanly when unmounting.
- **Global state (`AuthContext`):** Shared across routes and navigation chrome (logged-in user profile and JWT token).

### What Happens When an API Request Fails?
Axios rejects with an `AxiosError` (network timeout, `4xx` validation/conflict/auth error, or `5xx` server error). `extractApiErrorMessage` reads FastAPI's `detail` string or validation error list and renders a non-crashing `AlertBanner` while resetting loading/submitting flags in `finally`.

### How Should Loading and Error States Be Handled?
- Track explicit `loading` (for initial/page fetches) and `submitting` (for mutations) booleans.
- Render `Spinner` during fetches, empty-state placeholders when results are empty, and `AlertBanner` for errors or confirmations.
- Clear stale errors when retrying an action and always restore button/loading flags inside `finally`.

### Why Is Frontend Validation Not Sufficient?
Client-side checks (`min`, `max`, `required`, route guards like `AdminRoute`) only improve UX; anyone can bypass the React app using `curl`, Postman, or browser DevTools. All authentication, role checks, seat limits, and numeric constraints are enforced authoritatively by FastAPI and PostgreSQL constraints.

### How Can Stale Event Inventory Affect Booking?
If User A opens `/events/:id` showing `available_seats = 4`, and User B books 3 seats before User A clicks "Confirm Booking", User A's UI displays stale inventory. The backend rejects User A's request atomically with `409 Conflict` ("Insufficient available seats"), and `EventDetailsPage` catches the error, displays the conflict message, and immediately re-fetches `GET /api/events/:id` so the displayed seat count updates to `1`.

### How Do We Prevent Accidental Duplicate Submissions?
Every mutation button (`Register`, `Login`, `Confirm Booking`, `Cancel Booking`, `EventForm` submit, and Admin `Add Seats`/`Delete`) guards its handler with `if (submitting) return;` and binds `disabled={submitting}` (or `cancellingId === booking.id`) until the promise settles in `finally`. On the backend, concurrent booking/cancellation guards provide the ultimate safety net.
