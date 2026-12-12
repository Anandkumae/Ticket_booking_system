# System Architecture & Engineering Foundations

This document describes the Phase 2 foundation architecture of the **Event Ticket Booking System**, the rationale behind its structure, and key architectural trade-offs.

---

## 1. Layered Architecture Overview

```
React UI (pages, components, hooks, Axios client)
        │  HTTP / JSON
        ▼
FastAPI API Layer (routes, Pydantic schemas, dependencies)
        │
        ▼
Service Layer (business rules, transaction boundaries, orchestration)
        │
        ▼
Repository Layer (SQLAlchemy queries and persistence operations)
        │
        ▼
PostgreSQL (ACID relational database)
```

### Module Layout

#### Backend (`backend/app/`)
- `api/routes/`: HTTP endpoint definitions, status codes, and response wiring.
- `api/deps.py`: FastAPI dependency providers (`get_db`, service factories).
- `schemas/`: Pydantic request and response models (API contracts).
- `services/`: Business rules and orchestration (decoupled from HTTP).
- `repositories/`: Database query and persistence methods (decoupled from business logic).
- `models/`: SQLAlchemy 2.x ORM table definitions.
- `core/config.py`: Typed environment configuration via `pydantic-settings`.
- `core/database.py`: SQLAlchemy engine, `SessionLocal`, and session lifecycle dependency.
- `core/security.py`: Password hashing (`Argon2` via `pwdlib`) and JWT signing/verification (`PyJWT`).

#### Frontend (`frontend/src/`)
- `api/`: Axios client instance and typed endpoint wrappers.
- `hooks/`: React hooks encapsulating data fetching and UI state.
- `components/`: Reusable UI layout and presentation components.
- `pages/`: Route-level pages connected via React Router.

---

## 2. Core Architectural Concepts Explained

### Why We Need a Service Layer
The service layer holds business rules, validation that spans multiple entities, and workflow orchestration (e.g., future seat-reservation checks, transaction commits, and authorization rules). Keeping this out of FastAPI routes prevents HTTP handlers from becoming bloated, keeps business rules independent of HTTP transport details, and makes rules reusable across endpoints, background tasks, or CLI scripts.

### Why We Need a Repository Layer
The repository layer isolates SQLAlchemy queries and persistence details behind explicit domain-oriented methods. This keeps SQL/ORM expressions out of business services, centralizes query patterns (like locking or filtering), and makes services easier to test by allowing lightweight repository substitutes when testing edge cases (such as simulated database outages in the health check test).

### What Dependency Injection Means in FastAPI
FastAPI's `Depends(...)` mechanism automatically resolves and injects required collaborators (settings, database sessions, repositories, services, and current user contexts) into route handlers and nested dependencies. Benefits include:
- Request-scoped resource lifecycle management (sessions opened and reliably closed via generator dependencies).
- Clear, explicit dependency graphs per endpoint.
- Trivial test overrides via `app.dependency_overrides[...]`.

### Why Configuration Should Be Separated from Application Code
Storing secrets, database URLs, token lifetimes, and CORS origins in environment variables (`.env` locally, injected secrets in CI/production) via Pydantic `BaseSettings` prevents accidental credential leaks in Git, lets the exact same codebase run across development, test, staging, and production without code edits, and validates missing/malformed settings at startup.

### Why Alembic Is Needed
ORM models describe the desired schema in Python, but production databases evolve incrementally and cannot simply be dropped and recreated. Alembic tracks versioned, reversible database migrations (`upgrade` and `downgrade`), ensuring every developer machine, CI run, and deployment environment applies the exact same schema changes in a deterministic order.

### How SQLAlchemy Sessions Work
A SQLAlchemy `Session` acts as a unit-of-work and identity map over a database connection borrowed from the engine's connection pool (`Engine`):
1. `SessionLocal()` creates a session without auto-committing (`autocommit=False`).
2. Queries and ORM mutations run inside a database transaction.
3. Changes are persisted only on `commit()`; any unhandled exception triggers `rollback()`, leaving the database consistent.
4. `finally: db.close()` in `get_db_session()` returns the underlying connection to the pool when the request finishes.

---

## 3. Critical Thinking: Trade-offs & Comparisons

### Layered Architecture
- **Advantages:** Clear separation of concerns, easier unit/integration testing, predictable file organization, and simpler onboarding.
- **Disadvantages:** Extra boilerplate for very simple CRUD endpoints; risk of pass-through methods if teams over-abstract too early (mitigated here by avoiding generic base repositories or unused wrapper interfaces).

### Monolithic Architecture vs. Microservices
- **Monolith (chosen):** Single deployable backend, atomic ACID transactions across users/events/bookings without distributed sagas, fast local development, and simple debugging. Disadvantage: scales as a single unit and requires discipline to keep module boundaries clean.
- **Microservices:** Independent scaling and deployment per domain, fault isolation. Disadvantage: network latency, distributed transaction complexity (eventual consistency when reserving seats), higher operational overhead (service discovery, tracing, multiple CI/CD pipelines) — unjustified for this system's scope.

### SQLAlchemy ORM vs. Raw SQL
- **SQLAlchemy ORM (chosen):** Type-safe Python models (`Mapped[...]`), protection against SQL injection via parameterized queries, seamless integration with Alembic schema diffing, and expressive relationship loading, while still allowing `text(...)` or Core SQL when needed.
- **Raw SQL:** Maximum control over complex queries and zero ORM learning curve/overhead. Disadvantage: manual row-to-object mapping, higher risk of schema drift, and more verbose boilerplate for routine CRUD.

### Synchronous vs. Asynchronous Database Access
- **Synchronous SQLAlchemy + `psycopg` (chosen):** Simpler mental model, predictable stack traces, mature ecosystem, and straightforward transaction/locking behavior (`SELECT ... FOR UPDATE`). FastAPI runs `def` routes in an internal threadpool so the event loop is not blocked.
- **Asynchronous (`AsyncSession` + `asyncpg`):** Higher concurrency per worker for I/O-bound workloads. Disadvantage: stricter rules around lazy loading (`MissingGreenlet` errors), slightly more complex testing/Alembic setup, and unnecessary complexity unless handling very high concurrent connection counts.

### PostgreSQL vs. MongoDB for This Use Case
- **PostgreSQL (chosen):** An event ticket booking system relies on strong relational integrity (users, events, bookings, seat counts) and strict ACID transactions with row-level locking to prevent double-booking or overselling seats.
- **MongoDB:** Flexible schema for unstructured documents and horizontal sharding. Disadvantage: weaker fit for strict relational joins and multi-document transactional seat-inventory guarantees compared to PostgreSQL's native relational constraints and row locking.
