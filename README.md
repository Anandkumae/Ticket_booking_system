# Event Ticket Booking System

A full-stack, concurrency-safe **Event Ticket Booking System** built with **FastAPI**, **SQLAlchemy 2.x**, **PostgreSQL 16**, **Alembic**, **React**, **TypeScript**, and **Tailwind CSS**.

---

## 1. Problem Statement

Online event ticketing systems face two critical failure modes under real-world traffic:
1. **Race conditions and overselling:** Naive read-check-write inventory logic allows simultaneous requests for the last remaining seats to oversell capacity or lose updates.
2. **Broken access control and historical data loss:** Missing server-side RBAC, naive hard-deletion of events with bookings, or floating-point price arithmetic corrupts financial records and audit trails.

This project implements a layered, database-enforced booking platform that guarantees seat-inventory consistency under concurrent load, enforces server-side authentication and authorization, and preserves historical bookings through soft cancellation and `ON DELETE RESTRICT`.

---

## 2. Project Objectives

- Separate presentation, HTTP transport, business orchestration, and data-access concerns cleanly without unnecessary abstractions.
- Enforce relational integrity, fixed-precision `NUMERIC` pricing, timezone-aware timestamps, and `CHECK` constraints directly in PostgreSQL via Alembic migrations.
- Secure endpoints using Argon2 password hashing, HS256 JWT tokens, and server-side RBAC (`admin` vs. `user`) with controlled admin provisioning.
- Prevent overselling and duplicate seat restoration using single-transaction atomic conditional SQL `UPDATE`s.
- Deliver a responsive React + TypeScript + Tailwind CSS frontend integrated with FastAPI and backed by automated backend, concurrency, E2E, and frontend interaction tests.

---

## 3. Technology Stack

The original feature set is represented by two bundled commits (`6601b71`, `315d5ed`), so its original Red-Green-Refactor chronology cannot be verified from Git history. Follow-up backend changes use a test-first workflow. The ticket verification fix demonstrates it:

1. **Red** (`45de58f`): Added a regression test; it failed with `NameError: BookingStatus is not defined`.
2. **Green** (`b1b605a`): Imported the missing status enum; the regression passed.
3. **Refactor** (`8db9c9d`): Cleaned backend Ruff findings and reran the full test suite.
| **Security** | Argon2 (`pwdlib[argon2]`), JWT (`PyJWT`), `email-validator`, `CORSMiddleware` |
| **Data & Migrations** | PostgreSQL 16, SQLAlchemy 2.x, `psycopg` 3, Alembic |
| **Testing & Quality** | Pytest, FastAPI `TestClient`, Ruff, Vitest, React Testing Library, `jsdom` |
| **CI/CD & Packaging** | GitHub Actions, Docker Compose, multi-stage backend & Nginx frontend Dockerfiles |

| Backend Lint | `ruff check backend/app backend/tests` | Passed (`All checks passed!`) |
| Backend Test Suite | `backend/.venv/Scripts/python.exe -m pytest backend/tests -q` | **98 passed** |
| Frontend Interaction Tests | `npm --prefix frontend test` | **8 passed** |
| Frontend TypeScript + Production Build | `npm --prefix frontend run build` | Passed (`tsc -b` and Vite production build) |
        ▼
FastAPI API Layer (routes, Pydantic schemas, Depends() injection)
        │
Captured from the running application with seeded event data:

![Events dashboard](docs/screenshots/events-dashboard.png)

![Event details](docs/screenshots/event-details.png)
Service Layer (business rules, ACID transaction boundaries, RBAC helpers)
        │
        ▼
Public source repository: [Ticket_booking_system](https://github.com/Anandkumae/Ticket_booking_system).

Repository Layer (SQLAlchemy 2.x queries, atomic conditional UPDATEs)
        │
        ▼
PostgreSQL 16 (UNIQUE, CHECK, FOREIGN KEY ON DELETE RESTRICT, indexes)
- **GitHub Copilot Chat (VS Code):** Used in this assessment session to trace frontend/backend ticket-download failures, validate CORS behavior and PDF handling, add test-first backend coverage, resolve the ticket-verification `NameError`, remove the frontend download controls at the user's direction, and update this documentation.
- **Other tools:** No ChatGPT or Cursor usage is documented in the available workspace. Disclose any use outside these Copilot sessions and add its unedited session export to `prompts/` before submission.

- **Repository layout:**
  - `.github/workflows/ci.yml`: Automated backend & frontend CI pipeline with step summary reporting.
- Rejected an early rupee-glyph explanation after a direct ReportLab check showed that glyph rendered successfully; reverted that unsupported change. Added a regression test for ticket verification, observed the `BookingStatus` `NameError`, then fixed it.
- Kept authentication and authorization enabled while removing the ticket-download UI and its unused frontend API/blob helpers.
  - `frontend/`: React + TypeScript + Tailwind SPA (`src/`), Vitest suite (`src/__tests__/`), `Dockerfile`, and `nginx.conf`.
  - `docs/`: Detailed engineering and critical-thinking docs ([architecture.md](docs/architecture.md), [database-schema.md](docs/database-schema.md), [security.md](docs/security.md), [events-design.md](docs/events-design.md), [booking-engine.md](docs/booking-engine.md), [booking-cancellation.md](docs/booking-cancellation.md), [frontend.md](docs/frontend.md), [integration.md](docs/integration.md), [security-reliability-review.md](docs/security-reliability-review.md), [ci-cd-and-performance.md](docs/ci-cd-and-performance.md), [test-report.md](docs/test-report.md)).

- Verified with `98` backend Pytest tests, repository-wide Ruff checks, `8` Vitest interaction tests, a successful TypeScript/Vite production build, and live Uvicorn + Vite HTTP/CORS probes.

## 5. Database Design

Normalized 3-table PostgreSQL schema with UUID primary keys, `TIMESTAMPTZ` timestamps, and `NUMERIC` monetary columns (full ER diagram and rationale in [docs/database-schema.md](docs/database-schema.md)):
- Copilot sped up code navigation and regression-test authoring, but an initial diagnosis was wrong; checking it against runtime behavior prevented an unsupported fix. AI-generated changes were reviewed against tests and the running application.
- Complete raw Copilot conversation exports are not available in the local session store; its indexed assistant responses are truncated. See [prompts/README.md](prompts/README.md). Add complete, unedited exports before treating the submission as complete.
- **`users`**: `id` (UUID PK), `name`, `email` (`UNIQUE`), `password_hash`, `role` (`CHECK (role IN ('admin', 'user'))`), `created_at`.
- **`events`**: `id` (UUID PK), `event_code` (`UNIQUE`), `name`, `venue`, `category` (indexed), `event_datetime` (`TIMESTAMPTZ`, indexed), `ticket_price` (`NUMERIC(10, 2)`, `CHECK >= 0`), `available_seats` (`INTEGER`, `CHECK >= 0`), composite index `(category, event_datetime)`.
- **`bookings`**: `id` (UUID PK), `user_id` (FK -> `users.id ON DELETE RESTRICT`, indexed), `event_id` (FK -> `events.id ON DELETE RESTRICT`, indexed), `tickets` (`CHECK > 0`), `total_price` (`NUMERIC(12, 2)`, `CHECK >= 0`), `booked_at` (`TIMESTAMPTZ`), `status` (`CHECK (status IN ('confirmed', 'cancelled'))`), composite indexes `(user_id, booked_at)` and `(event_id, status)`.

---

## 6. API Endpoint Documentation

| Method & Endpoint | Auth / Role | Purpose | Key Status Codes |
|---|---|---|---|
| `GET /api/v1/health` | Public | API + PostgreSQL (`SELECT 1`) health check | `200`, `503` |
| `POST /api/auth/register` | Public | Register a standard `user` (Argon2 hash) | `201`, `409`, `422` |
| `POST /api/auth/login` | Public | Authenticate credentials & return Bearer JWT | `200`, `401`, `422` |
| `GET /api/auth/me` | Authenticated | Return current user profile (without hash) | `200`, `401` |
| `GET /api/admin/status` | Admin | Verify admin RBAC protection | `200`, `401`, `403` |
| `GET /api/events` | Public | List upcoming events (paginated) | `200`, `422` |
| `GET /api/events/search` | Public | Filter by name, venue, category, date, price (paginated) | `200`, `422` |
| `GET /api/events/{event_id}` | Public | Fetch single event details | `200`, `404` |
| `POST /api/events` | Admin | Create new event | `201`, `401`, `403`, `409`, `422` |
| `PUT /api/events/{event_id}` | Admin | Update event under row lock | `200`, `401`, `403`, `404`, `409`, `422` |
| `DELETE /api/events/{event_id}` | Admin | Delete event if no bookings exist | `204`, `401`, `403`, `404`, `409` |
| `POST /api/events/{event_id}/add-seats` | Admin | Atomically add seats (`seats > 0`) | `200`, `401`, `403`, `404`, `422` |
| `POST /api/events/{event_id}/book` | Authenticated | Atomically reserve seats & persist booking | `201`, `400`, `401`, `404`, `409`, `422` |
| `GET /api/bookings/my` | Authenticated | List caller's bookings with event summary (paginated) | `200`, `401` |
| `POST /api/bookings/{booking_id}/cancel` | Owner | Cancel confirmed upcoming booking & restore seats | `200`, `400`, `401`, `403`, `404`, `409` |

---

## 7. Authentication & Authorization

- Passwords are hashed with **Argon2** (`pwdlib`) and verified in constant time; plaintext passwords and hashes are never returned by API schemas.
- Public registration (`/api/auth/register`) unconditionally assigns `role = "user"` regardless of extra payload fields.
- Admin accounts are provisioned exclusively server-side via `python -m app.cli.bootstrap_admin`.
- JWT tokens are signed with HS256 (`SECRET_KEY` from environment) and require `exp` and `sub` claims on decode.
- FastAPI `CurrentUserDep` validates tokens (`401` if missing/expired/forged) and `AdminUserDep` enforces role checks (`403` for non-admin users). See [docs/security.md](docs/security.md).

---

## 8. Business Rules

1. Users must have unique case-insensitive emails; duplicate registrations return `409 Conflict`.
2. Events must have unique `event_code` values, non-negative `ticket_price`, and non-negative `available_seats`.
3. Public event listings show upcoming events (`event_datetime >= now` UTC) ordered chronologically with bounded pagination (`page_size <= 100`).
4. Ticket booking requires a strict positive integer (`StrictInt >= 1`), cannot target past/started events (`400`), and executes an atomic conditional `UPDATE events SET available_seats = available_seats - :tickets WHERE ... AND available_seats >= :tickets` + `INSERT INTO bookings` inside one transaction, snapshotting `total_price` at booking time.
5. Only the booking owner can cancel a `confirmed` booking prior to event start; cancellation transitions `status -> 'cancelled'` and restores seats in one transaction (`bookings` rows remain in PostgreSQL).
6. Events with existing bookings cannot be deleted (`409 Conflict` + PostgreSQL `ON DELETE RESTRICT`).

---

## 9. TDD Methodology

Features across Phases 4–11 followed a **Red → Green → Refactor** loop:
1. **Red:** Write failing unit, integration, constraint, or concurrency tests before implementing routes/services (`test_auth.py`, `test_events.py`, `test_bookings.py`, `test_cancellations.py`).
2. **Green:** Implement the minimal schema, repository, service, and route logic required to pass.
3. **Refactor & Harden:** Extract shared helpers, add Ruff checks, fix edge cases discovered during audit/live probes, and add regression tests (`test_security_and_reliability.py`, `AppInteractions.test.tsx`).

---

## 10. Setup & Configuration Instructions

### Prerequisites
- Docker & Docker Compose (for PostgreSQL 16)
- Python 3.11+ (tested on Python 3.13.7)
- Node.js 20+ & npm

### 1. Environment Variables & PostgreSQL Configuration

Copy the root and service environment templates:

```bash
cp .env.example .env
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

Key variables:
- `POSTGRES_PORT=5433` (maps container `5432` to host `5433` to avoid colliding with local Postgres on `5432`)
- `DATABASE_URL=postgresql+psycopg://ticket_user:ticket_password@localhost:5433/ticket_booking`
- `TEST_DATABASE_URL=postgresql+psycopg://ticket_user:ticket_password@localhost:5433/ticket_booking_test`
- `SECRET_KEY` (must be non-default and `>= 32` bytes when `APP_ENV` is not `development`/`test`)
- `CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]`
- `VITE_API_BASE_URL=http://localhost:8000/api`

Start PostgreSQL:

```bash
docker compose up -d
```

Create the dedicated test database:

```bash
docker exec ticket_booking_postgres psql -U ticket_user -d postgres -c "CREATE DATABASE ticket_booking_test OWNER ticket_user;"
```

### 2. Backend Setup

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head

# Bootstrap an admin user (optional for local UI testing)
python -m app.cli.bootstrap_admin --name "Platform Admin" --email "admin@example.com" --password "AdminPass123!"

uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## 11. Testing Instructions & Execution Report

### Run Backend Linting & Tests

```bash
cd backend
ruff check app tests
pytest -v
```

### Run Frontend Typecheck, Interaction Tests & Production Build

```bash
cd frontend
npm run typecheck
npm test
npm run build
```

### Latest Verified Execution Summary (see [docs/test-report.md](docs/test-report.md))

| Suite / Check | Command | Observed Result |
|---|---|---|
| Clean DB Migration | `alembic upgrade head` (fresh `ticket_booking_test`) | Passed (`0001_baseline -> 131844be5f6d (head)`) |
| Backend Lint | `ruff check app tests` | Passed (`All checks passed!`) |
| Backend Test Suite | `pytest -v` | **78 passed** (`test_health`, `test_models`, `test_auth`, `test_events`, `test_bookings`, `test_cancellations`, `test_e2e_journeys`, `test_security_and_reliability`) |
| Frontend Typecheck | `npm run typecheck` (`tsc --noEmit`) | Passed (0 errors) |
| Frontend Interaction Tests | `npm test` (`vitest run`) | **7 passed** (`src/__tests__/AppInteractions.test.tsx`) |
| Frontend Production Build | `npm run build` (`tsc -b && vite build`) | Passed (`dist/` emitted) |
| Frontend Dependency Audit | `npm audit` | `0 vulnerabilities` (247 packages) |

---

## 12. Screenshots

UI screenshots are not yet captured in `docs/screenshots/` because Chrome DevTools remote debugging (`DevToolsActivePort`) was unavailable on the verification host during automated runs. Once captured manually from the running app at `http://localhost:5173`, place screenshots for Events Dashboard, Event Details, My Bookings, and Admin Dashboard in `docs/screenshots/` and link them here.

---

## 13. Deployment

No remote cloud deployment URL is currently active. Production-ready container definitions ([backend/Dockerfile](backend/Dockerfile), [frontend/Dockerfile](frontend/Dockerfile), [frontend/nginx.conf](frontend/nginx.conf)) and the CI workflow ([.github/workflows/ci.yml](.github/workflows/ci.yml)) are prepared for decoupled deployment (see [docs/ci-cd-and-performance.md](docs/ci-cd-and-performance.md)).

---

## 14. My AI Usage

### Tools Used
- **Antigravity AI Agent (Gemini):** Assisted across Phases 2–12 with repository scaffolding, SQLAlchemy/Alembic schema design, FastAPI routes/services/repositories, Pytest unit/integration/concurrency suites, React/TypeScript/Tailwind UI pages, Vitest interaction tests, and architecture/security documentation.
- **ChatGPT / Cursor Usage:** *(Add notes here if you used ChatGPT or Cursor outside this Antigravity session, and include unedited conversation exports in `prompts/`.)*

### What AI Helped With & Code Generated
- Generated boilerplate and structured modules for FastAPI (`app/core/`, `app/models/`, `app/schemas/`, `app/repositories/`, `app/services/`, `app/api/`), Alembic migration `131844be5f6d`, the React SPA pages/components, Dockerfiles, and GitHub Actions CI.

### What Was Manually Reviewed, Changed, or Fixed
- Corrected `postcss` version constraint (`^10.4.24` → `^8.4.49`) in `frontend/package.json` and added `frontend/src/vite-env.d.ts` for `import.meta.env`.
- Fixed `alembic/env.py` so `os.getenv("DATABASE_URL")` overrides cached `get_settings()` during test database migrations.
- Identified missing UI read contracts before building Phase 8 pages (`GET /api/events/{id}` and `GET /api/bookings/my`) and fixed the `VITE_API_BASE_URL` prefix mismatch (`/api/v1` → `/api`).
- Caught that `email-validator` rejects `.local` reserved TLDs at login, and added Pydantic `EmailStr` validation inside `bootstrap_admin`.
- Fixed a duplicate `GET /api/auth/me` call on `AuthContext.login()` (`hydratedTokenRef`) and hardened `Settings`, JWT `require: ["exp", "sub"]`, CORS, global exception handling, and `search` parameter bounds during Phase 10 review.

### How Generated Code Was Verified
- Verified against a live PostgreSQL 16 Docker container via clean-database Alembic migrations (`upgrade head` / `downgrade base`), `78` Pytest tests (including multi-threaded `threading.Barrier` race tests for booking and cancellation, rollback simulation, and N+1 query counting), Ruff linting, `tsc --noEmit`, `7` Vitest interaction tests, `vite build`, and live Uvicorn + Vite HTTP/CORS probes.

### What I Learned & Limitations Encountered
- Learned how PostgreSQL `READ COMMITTED` re-evaluates `WHERE` predicates on locked rows, enabling safe single-statement conditional `UPDATE`s for both seat booking and booking cancellation without application-level retry loops.
- Encountered environment/tool limitations: Chrome remote debugging was unavailable on the local machine (preventing automated live browser UI screenshots), and Phase 1 requirements documentation (`docs/requirements.md`, etc.) was skipped because no initial assessment specification file was present when starting.
