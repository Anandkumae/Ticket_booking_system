The deployed project's link - https://ticket-booking-system-lyart.vercel.app/
# Event Ticket Booking System

A full-stack ticket booking application built with FastAPI, SQLAlchemy, PostgreSQL, React, TypeScript, and Tailwind CSS. It supports event discovery, authenticated checkout, ticket booking, booking cancellation, and administrator-managed events.

## Features

- Atomic seat reservations to prevent overselling under concurrent requests.
- Fixed-precision prices and PostgreSQL constraints for data integrity.
- JWT authentication, Argon2 password hashing, and server-side role checks.
- Event discovery, checkout, booking history, and cancellation workflows.
- Alembic database migrations and automated backend/frontend tests.
- Ticket download controls are currently removed from the frontend; the backend route remains.

## Technology

| Area | Tools |
|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Axios |
| Backend | Python 3.11+, FastAPI, SQLAlchemy 2, Pydantic |
| Database | PostgreSQL 16, Alembic, psycopg 3 |
| Security | JWT (PyJWT), Argon2 (`pwdlib`), role-based authorization |
| Quality | Pytest, Ruff, Vitest, React Testing Library |

## Architecture

```text
React SPA -> FastAPI routes -> services -> repositories -> PostgreSQL
```

The API layer validates requests and authentication, services implement booking rules, and repositories handle database access. Conditional SQL updates reserve seats inside database transactions.

## API Overview

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| `POST` | `/api/auth/register` | Public | Register a user |
| `POST` | `/api/auth/login` | Public | Obtain a bearer token |
| `GET` | `/api/events` | Public | Browse events |
| `GET` | `/api/events/{event_id}` | Public | View event details |
| `POST` | `/api/events/{event_id}/checkout` | Authenticated | Start checkout |
| `POST` | `/api/events/{event_id}/checkout/confirm` | Authenticated | Confirm a booking |
| `GET` | `/api/bookings/my` | Authenticated | List the caller's bookings |
| `POST` | `/api/bookings/{booking_id}/cancel` | Booking owner | Cancel an eligible booking |

## Local Setup

### Requirements

- Python 3.11 or later
- Node.js 20 or later and npm
- Docker and Docker Compose

### Environment and database

Copy the environment templates and start PostgreSQL:

```bash
cp .env.example .env
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
docker compose up -d
```

On Windows PowerShell, use `Copy-Item` instead of `cp`. Create the test database if you intend to run backend tests:

```bash
docker exec ticket_booking_postgres psql -U ticket_user -d postgres -c "CREATE DATABASE ticket_booking_test OWNER ticket_user;"
```

### Backend

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment (`.\.venv\Scripts\Activate.ps1` in PowerShell, or `source .venv/bin/activate` on macOS/Linux), then run:

```bash
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Optionally create an administrator for event management in a second backend terminal:

```bash
python -m app.cli.bootstrap_admin --name "Platform Admin" --email "admin@example.com" --password "AdminPass123!"
```

### Frontend

In a separate terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>. The default API URL is `http://localhost:8000/api`; configure `VITE_API_BASE_URL` if the backend uses another address.

## Verification

Run backend checks from `backend/`:

```bash
ruff check app tests
pytest -q
```

Run frontend CI checks from `frontend/`:

```bash
npm ci
npm run typecheck
npm test
npm run build
```

Latest verified results on December 12, 2026:

| Check | Result |
|---|---|
| Backend test suite | 98 passed |
| Backend Ruff | Passed with no findings |
| Frontend tests | 8 passed |
| Frontend typecheck | Passed |
| Frontend production build | Passed |
| Frontend clean install | `npm ci` installed 246 packages; 0 vulnerabilities |

See [docs/test-report.md](docs/test-report.md) for module counts and known warnings.

## Test-First History

The original feature set is represented by bundled commits, so its original Red-Green-Refactor sequence cannot be verified from Git history. A later ticket-verification fix demonstrates the workflow:

1. Red: `45de58f` added a regression test that failed with `NameError: BookingStatus is not defined`.
2. Green: `b1b605a` imported the missing enum and passed the focused test.
3. Refactor: `8db9c9d` cleaned Ruff findings; the full backend suite passed.

These AI-assisted commits include the GitHub Copilot co-author trailer.

## Screenshots

Captured from the running app with seeded event data:

![Events dashboard](docs/screenshots/events-dashboard.png)

![Event details](docs/screenshots/event-details.png)

## Repository and Deployment

Public source repository: <https://github.com/Anandkumae/Ticket_booking_system>.

For a Render backend Docker service, set the root directory to `backend` so the Docker build context contains the backend files. Attach a Render PostgreSQL database and set the service's `DATABASE_URL` to that database's internal URL. The backend accepts Render's standard `postgresql://` URL and selects its installed psycopg 3 driver automatically. Also set a unique `SECRET_KEY` of at least 32 bytes, `APP_ENV=production`, and `DEBUG=false`.

No cloud deployment URL is currently active. Container definitions and CI configuration are in the repository. Local assessment commits may need to be pushed before the public repository reflects them; a verified Git bundle is also available as `TicketBookingSystem-assessment.bundle`.

## My AI Usage

### Tools Used

The project's earlier documentation records use of Antigravity AI Agent (Gemini) for scaffolding, backend/frontend implementation, tests, and technical documentation. GitHub Copilot Chat (VS Code) was used in this assessment session to investigate the ticket-download failure, validate backend behavior, write and run a test-first regression, fix the ticket-verification `NameError`, address Ruff findings, remove the frontend download UI at the user's direction, and update project documentation.

### Review and Reflection

AI assistance accelerated code navigation and test authoring. An early hypothesis about the rupee glyph was disproved by a direct ReportLab render check and reverted; this reinforced validating suggestions against runtime behavior instead of accepting an explanation untested. The `BookingStatus` issue was confirmed with a failing test before the implementation fix, and all final backend/frontend checks were rerun.

### Conversation History

Complete, unedited Copilot conversation exports are not included yet. The local index contains session IDs `efc04152-19c0-4d03-8890-295dcaf91a9a` and `ce75eaf9-46a8-4990-adeb-8babd2f4f12f`, but its assistant replies are truncated and it omits tool interactions. See [prompts/README.md](prompts/README.md); add complete exports for every AI tool and assessment session before submission. The current public GitHub remote also needs the local commits pushed before it reflects this work.
