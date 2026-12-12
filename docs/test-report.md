# Test Execution Report

This report records the verified automated test, migration, lint, and build checks executed on the **Event Ticket Booking System**.

---

## 1. Test Environment

- **OS:** Windows (`win32`)
- **Python:** 3.13.7 (`backend/.venv`)
- **Node.js / npm:** v20.20.2 / 10.8.2
- **Database:** PostgreSQL 16 Alpine (`docker-compose.yml`, container `ticket_booking_postgres` on port `5433`, fresh test DB `ticket_booking_test`)

---

## 2. Clean Database Migration Check

Verified by dropping and recreating `ticket_booking_test`, then running `alembic upgrade head`:
- `0001_baseline`: initial baseline
- `131844be5f6d`: `create users events and bookings tables` (`users`, `events`, `bookings`, PKs, `UNIQUE`, `CHECK`, `FOREIGN KEY ... ON DELETE RESTRICT`, and indexes)
- Verified reversibility via `alembic downgrade base` followed by `alembic upgrade head`.

---

## 3. Backend Test Suite (`pytest -v` — 78 Passed)

| Test Module | Count | Coverage Summary |
|---|---|---|
| `tests/test_health.py` | 2 | Live PostgreSQL `200 OK` health check; `503` degraded handling |
| `tests/test_models.py` | 12 | UUID PKs, `Decimal` prices, `TIMESTAMPTZ`, 1:N relationships, `UNIQUE`, `CHECK`, FK enforcement, `ON DELETE RESTRICT` |
| `tests/test_auth.py` | 18 | Registration, Argon2 hashing, role escalation prevention, duplicate email (`409`), invalid email/password (`422`), login (`200`/`401`), missing/expired/forged JWT (`401`), normal-user `403` vs. admin `200` |
| `tests/test_events.py` | 11 | Admin event CRUD, duplicate `event_code` (`409`), `404` handling, upcoming-only pagination, multi-filter search, seat additions & negative rejection, delete protection when bookings exist |
| `tests/test_bookings.py` | 14 | `StrictInt` validation unit test, booking calculation & price snapshot, insufficient inventory (`409`), invalid/zero/negative/decimal quantities (`422`), past event (`400`), `404`, `401`, `/api/bookings/my`, rollback on mid-tx error, 2-user race (`5` seats, `4+4`), 10-user burst (`5` seats) |
| `tests/test_cancellations.py` | 8 | Owner cancel + seat restoration + soft-delete retention, non-owner `403`, `404`, `401`, repeat cancel `409`, started event `400`, mid-tx rollback, 5-thread concurrent cancel race |
| `tests/test_e2e_journeys.py` | 5 | End-to-end Scenarios 1–5 (user booking journey, admin event lifecycle, cancel & restore, cross-user reject, concurrent last seats) |
| `tests/test_security_and_reliability.py` | 8 | Production `SECRET_KEY`/`DEBUG` guard, JWT missing `exp` rejection, SQLi & `ILIKE` wildcard safety, oversized query param `422`, CORS preflight restrictions, sanitized `500` error, N+1 query count (`<= 3` `SELECT`s for 10 bookings) |
| **Total** | **78** | **78 passed, 0 failed** |

Backend static check:
- `ruff check app tests` -> `All checks passed!`

---

## 4. Frontend Checks (`tsc`, `vitest`, `vite build`, `npm audit`)

| Check | Result | Notes |
|---|---|---|
| `npm run typecheck` (`tsc --noEmit`) | Passed | 0 TypeScript errors across `src/` and `src/__tests__/` |
| `npm test` (`vitest run`) | **7 passed** | Login error & duplicate-submit guard, single `/auth/me` fetch on login, search filters & empty state, sold-out disabled state, `409` stale-inventory refresh, booking cancel & started-event guard, `AdminRoute` non-admin redirect |
| `npm run build` (`tsc -b && vite build`) | Passed | Emits production `dist/` assets (`CSS` + `JS`) |
| `npm audit` | **0 vulnerabilities** | Audited 247 packages |
