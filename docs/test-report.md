# Test Execution Report

Latest verified checks for the **Event Ticket Booking System**, run on December 12, 2026.

## Environment

- OS: Windows (`win32`)
- Python: 3.13.7 (`backend/.venv`)
- Node.js / npm: v20.20.2 / 10.8.2
- Database: PostgreSQL test database configured by `backend/tests/conftest.py`

## Backend

| Check | Command | Result |
|---|---|---|
| Full test suite | `backend/.venv/Scripts/python.exe -m pytest backend/tests -q` | **98 passed** |
| Ruff | `backend/.venv/Scripts/python.exe -m ruff check backend/app backend/tests` | Passed, no findings |

| Test module | Count |
|---|---:|
| `test_auth.py` | 18 |
| `test_bookings.py` | 15 |
| `test_cancellations.py` | 8 |
| `test_checkout.py` | 15 |
| `test_e2e_journeys.py` | 5 |
| `test_events.py` | 16 |
| `test_health.py` | 2 |
| `test_models.py` | 12 |
| `test_security_and_reliability.py` | 7 |
| **Total** | **98** |

The checkout tests include ticket PDF generation/download persistence and public ticket verification, including attendee-name masking.

## Frontend

| Check | Command | Result |
|---|---|---|
| Clean install | `npm ci` | Passed (246 packages installed; 0 vulnerabilities) |
| Interaction tests | `npm --prefix frontend test` | **8 passed** |
| TypeScript typecheck | `npm --prefix frontend run typecheck` | Passed |
| Production build | `npm --prefix frontend run build` | Passed (Vite production build) |

The frontend suite covers authentication, event discovery, checkout confirmation, booking cancellation, and route authorization. Ticket download controls have been removed from the frontend.

## Warnings

The backend suite passes with three dependency/configuration warnings: Starlette's `TestClient` integration with `httpx` is deprecated, Alembic falls back to a legacy `prepend_sys_path` separator, and one JWT security test uses a 27-byte test key. These warnings did not fail tests. A dependency audit and clean-database migration cycle were not rerun for this report.
