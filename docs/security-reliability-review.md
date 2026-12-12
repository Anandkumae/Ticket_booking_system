# Pre-Production Security & Reliability Review

This report documents the Phase 10 senior engineering review of the **Event Ticket Booking System**, covering discovered issues, implemented fixes, regression tests, dependency checks, and what the automated suite proves vs. does not prove.

---

## 1. Discovered Problems & Remediation (7-Step Analysis)

### Issue 1: Weak/Default `SECRET_KEY` and `DEBUG=true` Allowed Outside Development
- **Root Cause:** `Settings` in `backend/app/core/config.py` provided a hardcoded fallback `secret_key` without validating `app_env`, key entropy/length, or `debug` flag in staging/production.
- **Impact:** Deploying to production without overriding `SECRET_KEY` would allow any attacker who reads the repository to forge valid `admin` JWTs.
- **How to Reproduce:** Instantiate `Settings(app_env="production")` without `SECRET_KEY` or with `SECRET_KEY="short"`; prior to the fix, startup succeeded silently.
- **Possible Fixes & Trade-offs:**
  1. *Remove the default `secret_key` completely:* Maximum strictness, but adds friction for local dev/test bootstrapping.
  2. *Add a Pydantic `@model_validator(mode="after")` rejecting placeholder secrets, secrets under 32 bytes, and `debug=True` when `app_env` is outside `{development, test}`:* Keeps local quick-start frictionless while failing fast in staging/production.
- **Implemented Fix:** Option 2 in [config.py](file:///D:/TicketBookingSystem/backend/app/core/config.py).
- **Regression Test:** `test_production_rejects_default_or_short_secret_key` in [test_security_and_reliability.py](file:///D:/TicketBookingSystem/backend/tests/test_security_and_reliability.py).

### Issue 2: JWT Decoder Accepted Tokens Without an `exp` Claim
- **Root Cause:** `decode_access_token()` in `backend/app/core/security.py` called `jwt.decode(...)` without requiring `"exp"` and `"sub"` claims (PyJWT only checks `exp` if present by default).
- **Impact:** Any signed JWT omitted or stripped of `exp` would act as a never-expiring credential.
- **How to Reproduce:** Sign `{"sub": "<user_id>", "role": "user"}` with `settings.secret_key` omitting `exp` and call `GET /api/auth/me`.
- **Possible Fixes & Trade-offs:**
  1. *Pass `options={"require": ["exp", "sub"]}` to `jwt.decode`:* Standard PyJWT enforcement with zero runtime overhead.
  2. *Manually inspect payload keys after decoding:* Error-prone duplication of library logic.
- **Implemented Fix:** Option 1 in [security.py](file:///D:/TicketBookingSystem/backend/app/core/security.py).
- **Regression Test:** `test_token_without_exp_claim_rejected` in [test_security_and_reliability.py](file:///D:/TicketBookingSystem/backend/tests/test_security_and_reliability.py).

### Issue 3: Missing Global Unhandled Exception Handler & Application Logging
- **Root Cause:** `backend/app/main.py` passed `debug=settings.debug` directly to FastAPI with no logging configuration and no global `SQLAlchemyError` / `Exception` handlers.
- **Impact:** Unexpected database errors or runtime failures returned unstructured plain-text responses (or risked exposing stack traces if `debug=True`), and auth/booking/cancellation actions left no server-side audit trail.
- **How to Reproduce:** Raise an unhandled `RuntimeError` or `SQLAlchemyError` inside a dependency or service during an API call.
- **Possible Fixes & Trade-offs:**
  1. *Centralized logging (`app/core/logging.py`) + global `@app.exception_handler` for `SQLAlchemyError` and `Exception` returning sanitized `500 {"detail": "Internal server error"}`:* Consistent JSON error contract, zero internal leaks, full server-side tracebacks.
  2. *Try/except wrappers in every route handler:* Repetitive and easy to miss on new endpoints.
- **Implemented Fix:** Option 1 in [logging.py](file:///D:/TicketBookingSystem/backend/app/core/logging.py), [main.py](file:///D:/TicketBookingSystem/backend/app/main.py), [auth_service.py](file:///D:/TicketBookingSystem/backend/app/services/auth_service.py), and [booking_service.py](file:///D:/TicketBookingSystem/backend/app/services/booking_service.py).
- **Regression Test:** `test_unhandled_exception_returns_sanitized_500_json` in [test_security_and_reliability.py](file:///D:/TicketBookingSystem/backend/tests/test_security_and_reliability.py).

### Issue 4: Over-Permissive CORS Methods, Headers, and Credentials Flag
- **Root Cause:** `CORSMiddleware` in `backend/app/main.py` allowed `allow_methods=["*"]`, `allow_headers=["*"]`, and `allow_credentials=True` even though authentication uses stateless `Authorization: Bearer` headers rather than cookies.
- **Impact:** Widens cross-origin attack surface unnecessarily beyond what the SPA requires.
- **How to Reproduce:** Send an `OPTIONS` preflight request to `/api/events`; prior to the fix, `Access-Control-Allow-Credentials: true` and wildcard methods/headers were returned.
- **Possible Fixes & Trade-offs:**
  1. *Restrict to explicit `allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"]`, `allow_headers=["Authorization", "Content-Type"]`, `allow_credentials=False`:* Follows least privilege cleanly for Bearer-token SPAs.
  2. *Keep wildcard headers with `allow_credentials=False`:* Slightly more flexible if custom tracing headers are added later, less explicit.
- **Implemented Fix:** Option 1 in [main.py](file:///D:/TicketBookingSystem/backend/app/main.py).
- **Regression Test:** `test_cors_preflight_restricts_origins_methods_and_headers` in [test_security_and_reliability.py](file:///D:/TicketBookingSystem/backend/tests/test_security_and_reliability.py).

### Issue 5: Unbounded Query String Lengths in `GET /api/events/search`
- **Root Cause:** `name`, `venue`, and `category` query parameters in `backend/app/api/routes/events.py` had no `max_length`.
- **Impact:** Clients could submit arbitrarily long strings to `ILIKE` queries, causing unnecessary query parsing and memory/CPU load.
- **How to Reproduce:** Request `GET /api/events/search?name=<10000 chars>`; prior to the fix it executed `ILIKE` against PostgreSQL.
- **Possible Fixes & Trade-offs:**
  1. *Add `Query(max_length=200)` (`100` for `category`) matching DB column lengths:* Fast validation at the API boundary with `422`.
  2. *Silently truncate in repository:* Masks invalid client requests instead of failing explicitly.
- **Implemented Fix:** Option 1 in [events.py](file:///D:/TicketBookingSystem/backend/app/api/routes/events.py).
- **Regression Test:** `test_search_rejects_oversized_filter_strings` in [test_security_and_reliability.py](file:///D:/TicketBookingSystem/backend/tests/test_security_and_reliability.py).

### Issue 6 (Discovered in Phase 9 Live Probe): Reserved `.local` Domain Accepted at Admin Bootstrap
- **Root Cause:** `bootstrap_admin()` normalized email strings without validating via `EmailStr`, allowing `admin@ticketbooking.local` to be inserted into PostgreSQL even though `POST /api/auth/login` uses `EmailStr` (`email-validator`), which rejects `.local` reserved TLDs.
- **Impact:** A bootstrapped admin using `.local` could never sign in through the API.
- **Implemented Fix:** Validated admin email with `TypeAdapter(EmailStr).validate_python(...)` in [auth_service.py](file:///D:/TicketBookingSystem/backend/app/services/auth_service.py).

---

## 2. Security, Reliability & Dependency Summary

- **Password Hashing:** Argon2 (`pwdlib.PasswordHash.recommended()`), random per-user salt, hashes never returned in `UserResponse`.
- **JWT & RBAC:** HS256 signed JWTs requiring `exp` and `sub`; `AdminUserDep` protects all admin routes (`401` unauthenticated, `403` normal user); public registration ignores caller-supplied `role`.
- **SQL Injection & Input Validation:** All queries use SQLAlchemy bound parameters plus `_escape_like()` in `EventRepository`; Pydantic enforces strict integer tickets (`StrictInt >= 1`), `Decimal` non-negative prices, and UTC-normalized datetimes.
- **Transaction & Connection Reliability:** Request-scoped SQLAlchemy sessions (`pool_pre_ping=True`, `finally: db.close()`), single-transaction atomic conditional `UPDATE`s for booking and cancellation, and explicit `rollback()` on failures.
- **Dependency Audit:** `npm audit` reported `0 vulnerabilities` across 237 audited npm packages; backend dependencies use current pinned ranges (`fastapi 0.167.0`, `sqlalchemy 2.0.59`, `psycopg 3.3.10`, `PyJWT 2.15.1`, `pwdlib 0.4.2`, `pydantic 2.14.4`).

---

## 3. What These Tests Prove vs. What They Do Not Prove

### What the Automated Suite Proves
1. **PostgreSQL concurrency & ACID safety:** Multi-threaded tests over independent DB connections (`threading.Barrier`) prove that simultaneous booking requests cannot oversell remaining seats and simultaneous cancellations cannot double-restore seats, and mid-transaction exceptions roll back atomically.
2. **Schema & referential integrity:** Real PostgreSQL `CHECK`, `UNIQUE`, `NOT NULL`, and `FOREIGN KEY (... ON DELETE RESTRICT)` constraints hold even below the application layer.
3. **Auth, RBAC, and input contracts:** Registration, login, expired/forged/no-`exp` JWT rejection, normal-user `403` isolation, cross-user cancellation `403`, SQLi/wildcard escaping, sanitized `500` responses, and CORS restrictions all hold on the FastAPI app.
4. **Frontend interaction & error handling:** Vitest + React Testing Library tests prove that forms disable duplicate submits, route guards redirect unauthorized users, sold-out/started events disable booking, conflict errors re-sync stale seat counts, and cancellation updates bookings cleanly.

### What These Tests Do Not Prove
1. **Multi-instance horizontal scale or load/latency SLAs:** Tests run against a single local PostgreSQL container and Python process, not high-throughput production traffic across multiple workers or network partitions.
2. **Live browser rendering under Chrome DevTools:** Chrome remote debugging was unavailable on the host, so UI interaction tests ran under `jsdom` with mocked API modules rather than clicking inside a live Chrome instance.
3. **Production infrastructure controls:** TLS termination, reverse-proxy rate limiting / brute-force lockout, JWT revocation/refresh rotation, and secret-manager rotation are architectural deployment controls outside the local test suite.
