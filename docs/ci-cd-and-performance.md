# CI/CD, Deployment Strategy & Performance Review

This document summarizes the Phase 11 GitHub Actions CI pipeline, decoupled deployment architecture, performance audit findings, and critical thinking concepts.

---

## 1. GitHub Actions CI Pipeline (`.github/workflows/ci.yml`)

Triggered on `push` and `pull_request` targeting `main`:

1. **`backend` Job:**
   - Starts a PostgreSQL 16 service container (`pg_isready` healthcheck).
   - Sets up Python 3.12 with pip caching and installs `backend/requirements.txt`.
   - Runs `ruff check app tests`.
   - Applies `alembic upgrade head` against the PostgreSQL service.
   - Runs `pytest` across all 78 automated tests.
2. **`frontend` Job:**
   - Sets up Node.js 20 with npm caching and runs `npm ci`.
   - Runs `npm run typecheck` (`tsc --noEmit`).
   - Runs `npm test` (`vitest run` interaction tests).
   - Runs `npm run build` (`tsc -b && vite build`) and uploads `frontend/dist` as a workflow artifact.
3. **`ci-summary` Job (`if: always()`):**
   - Publishes the combined pass/fail summary to `$GITHUB_STEP_SUMMARY` and exits non-zero if any upstream job failed.

---

## 2. Deployment Strategy (Decoupled Architecture)

The system is packaged via [backend/Dockerfile](file:///D:/TicketBookingSystem/backend/Dockerfile) and [frontend/Dockerfile](file:///D:/TicketBookingSystem/frontend/Dockerfile) (+ [nginx.conf](file:///D:/TicketBookingSystem/frontend/nginx.conf)) for independent deployment:

1. **React Frontend (Static CDN / Nginx / Vercel / Netlify):**
   - Built into static assets (`dist/`) with `VITE_API_BASE_URL` pointing to the deployed FastAPI origin.
   - Zero server-side secrets; globally cacheable static bundles with SPA fallback (`try_files $uri $uri/ /index.html`).
2. **FastAPI Backend (Container / Render / Fly.io / ECS / Cloud Run):**
   - Runs `alembic upgrade head` before starting `uvicorn app.main:app` as non-root `appuser`.
   - Secrets (`DATABASE_URL`, `SECRET_KEY`, `CORS_ORIGINS`, `APP_ENV=production`, `DEBUG=false`) are injected purely via platform environment variables / secret stores—never committed to Git.
3. **PostgreSQL Database (Managed RDS / Neon / Cloud SQL / Railway Postgres):**
   - Automated daily backups, TLS connections, private networking where supported, and point-in-time recovery.

---

## 3. Performance Audit

- **Pagination:** `GET /api/events`, `GET /api/events/search`, and `GET /api/bookings/my` all enforce bounded pagination (`page >= 1`, `1 <= page_size <= 100`) and SQL `OFFSET`/`LIMIT`.
- **Database Indexes:** Unique B-tree indexes on `users.email` and `events.event_code`; query indexes on `events.category`, `events.event_datetime`, `(category, event_datetime)`, `bookings.user_id`, `bookings.event_id`, `(user_id, booked_at)`, and `(event_id, status)`.
- **N+1 Query Prevention:** `BookingRepository.list_user_bookings` uses `joinedload(Booking.event)` and is regression-tested (`test_my_bookings_avoids_n_plus_one_queries`) to execute `<= 3` queries regardless of booking count.
- **Database Connection Pooling:** `backend/app/core/database.py` configures explicit pooling (`pool_pre_ping=True`, `pool_size=10`, `max_overflow=20`, `pool_timeout=30`, `pool_recycle=1800`) via `Settings` to reuse TCP connections and discard stale ones.
- **Excessive API Requests:**
  - `EventsDashboardPage` submits searches on explicit form submit rather than per-keystroke.
  - Audited and fixed `AuthContext.login()` (`hydratedTokenRef`), eliminating a duplicate `GET /api/auth/me` call on login (verified via `AppInteractions.test.tsx`).

---

## 4. Critical Thinking Answers

### Continuous Integration vs. Continuous Delivery
- **Continuous Integration (CI):** Automatically building, linting, migrating, and running tests on every commit/PR so integration regressions are caught immediately.
- **Continuous Delivery (CD):** Extending CI so every passing build is packaged and verified ready to deploy to staging/production with a single manual approval click.

### Continuous Delivery vs. Continuous Deployment
- **Continuous Delivery** stops at a human approval gate before releasing to production.
- **Continuous Deployment** automatically deploys every commit that passes the pipeline straight to production without manual intervention (requiring strong automated test coverage, canary/blue-green rollouts, and automated rollback triggers).

### Why Automated Tests Should Run Before Deployment
Running unit, integration, migration, concurrency, and frontend interaction tests prior to deployment catches broken schemas, authorization regressions, and race conditions before users or production data are affected.

### What Is a Rollback?
Reverting a failing release back to the last known healthy application artifact (and, when safe and backward-compatible, reversing or compensating schema migrations) to restore service rapidly. Forward-compatible ("expand-and-contract") migrations ensure an older app binary can still run if rolled back.

### What Is a Health Check?
An automated probe endpoint (`GET /api/v1/health`) verified by orchestrators/load balancers to confirm both the API process and critical dependencies (PostgreSQL `SELECT 1`) are healthy before routing traffic (`200 OK`) or pulling an unhealthy instance out of rotation (`503 Service Unavailable`).

### How Do You Monitor a Production Application?
1. **Logs:** Centralized structured logs (request method/path, latency, status codes, stack traces, auth/booking/cancellation events).
2. **Metrics:** Request rate, error rate (`4xx`/`5xx`), p95/p99 latency, DB pool saturation, CPU/memory, and deadlocks.
3. **Alerting & Health Probes:** Uptime checks on `/api/v1/health` and alerts on elevated `5xx` rates or DB connection failures.

### How Would You Handle a Failed Deployment?
1. Stop traffic cutover / halt rollout immediately.
2. Roll back to the previous healthy container/build artifact.
3. Inspect logs, health check output, and migration state to diagnose root cause.
4. Reproduce and add a regression test locally before re-deploying.

### What Is Horizontal Scaling?
Running multiple stateless FastAPI instances behind a load balancer to handle more concurrent requests and provide high availability. Because JWT verification is stateless and seat locking lives in PostgreSQL (`UPDATE ... WHERE available_seats >= :tickets`), adding API instances scales cleanly as long as DB connection pool sizes stay within PostgreSQL's `max_connections` budget (e.g., via PgBouncer at higher instance counts).

### Why Is Database Connection Pooling Needed?
Opening a fresh PostgreSQL TCP + TLS + authentication handshake per HTTP request adds tens of milliseconds of latency and exhausts database memory/process limits under load. A connection pool (`QueuePool`) keeps warm connections ready in memory, bounds concurrency, and recycles stale sockets safely.
