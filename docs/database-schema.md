# Database Schema & Design Rationale

This document describes the normalized PostgreSQL relational schema introduced in Phase 3, implemented via SQLAlchemy 2.x models and Alembic migrations.

## Access Control

The latest Alembic migration enables PostgreSQL row-level security (RLS) on
`users`, `events`, `bookings`, and `tickets`. It intentionally creates no
policies: untrusted database roles, including Supabase's `anon` and
`authenticated` API roles, cannot read or modify these tables directly. The
application accesses data through the FastAPI backend. Its database role must
own these tables or have `BYPASSRLS`; do not expose that role's credentials to
clients. RLS is enabled but not forced, so the table owner can continue to
operate the backend.

---

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ BOOKINGS : "places"
    EVENTS ||--o{ BOOKINGS : "receives"

    USERS {
        uuid id PK
        varchar(120) name
        varchar(255) email UK
        varchar(255) password_hash
        varchar(20) role "CHECK (admin | user)"
        timestamptz created_at
    }

    EVENTS {
        uuid id PK
        varchar(50) event_code UK
        varchar(200) name
        varchar(200) venue
        varchar(100) category
        timestamptz event_datetime
        numeric(10,2) ticket_price "CHECK (>= 0)"
        integer available_seats "CHECK (>= 0)"
    }

    BOOKINGS {
        uuid id PK
        uuid user_id FK "ON DELETE RESTRICT"
        uuid event_id FK "ON DELETE RESTRICT"
        integer tickets "CHECK (> 0)"
        numeric(12,2) total_price "CHECK (>= 0)"
        timestamptz booked_at
        varchar(20) status "CHECK (confirmed | cancelled)"
    }
```

---

## 2. Tables, Constraints & Indexes

### `users`
| Column | Type | Constraints |
|---|---|---|
| `id` | `UUID` | Primary key (`pk_users`), default `gen_random_uuid()` |
| `name` | `VARCHAR(120)` | `NOT NULL` |
| `email` | `VARCHAR(255)` | `NOT NULL`, `UNIQUE` (`uq_users_email`) |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` |
| `role` | `VARCHAR(20)` | `NOT NULL`, default `'user'`, `CHECK (role IN ('admin', 'user'))` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` |

### `events`
| Column | Type | Constraints |
|---|---|---|
| `id` | `UUID` | Primary key (`pk_events`), default `gen_random_uuid()` |
| `event_code` | `VARCHAR(50)` | `NOT NULL`, `UNIQUE` (`uq_events_event_code`) |
| `name` | `VARCHAR(200)` | `NOT NULL` |
| `venue` | `VARCHAR(200)` | `NOT NULL` |
| `category` | `VARCHAR(100)` | `NOT NULL`, indexed (`ix_events_category`) |
| `event_datetime` | `TIMESTAMPTZ` | `NOT NULL`, indexed (`ix_events_event_datetime`) |
| `ticket_price` | `NUMERIC(10, 2)` | `NOT NULL`, `CHECK (ticket_price >= 0)` |
| `available_seats` | `INTEGER` | `NOT NULL`, `CHECK (available_seats >= 0)` |

Additional indexes:
- `ix_events_category_event_datetime (category, event_datetime)` for category-filtered chronological listings.

### `bookings`
| Column | Type | Constraints |
|---|---|---|
| `id` | `UUID` | Primary key (`pk_bookings`), default `gen_random_uuid()` |
| `user_id` | `UUID` | `NOT NULL`, FK -> `users.id` (`ON DELETE RESTRICT`), indexed (`ix_bookings_user_id`) |
| `event_id` | `UUID` | `NOT NULL`, FK -> `events.id` (`ON DELETE RESTRICT`), indexed (`ix_bookings_event_id`) |
| `tickets` | `INTEGER` | `NOT NULL`, `CHECK (tickets > 0)` |
| `total_price` | `NUMERIC(12, 2)` | `NOT NULL`, `CHECK (total_price >= 0)` |
| `booked_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` |
| `status` | `VARCHAR(20)` | `NOT NULL`, default `'confirmed'`, `CHECK (status IN ('confirmed', 'cancelled'))` |

Additional indexes:
- `ix_bookings_user_id_booked_at (user_id, booked_at)` for user booking history ordered by time.
- `ix_bookings_event_id_status (event_id, status)` for querying active/cancelled bookings per event.

---

## 3. Critical Thinking & Design Decisions

### Why Should `email` Be Unique at the Database Level?
Application-level checks (`SELECT` before `INSERT`) suffer from race conditions (TOCTOU): two concurrent registrations with the same email can both pass the `SELECT` check before either commits. A database `UNIQUE` constraint (`uq_users_email`) enforces uniqueness atomically at commit time regardless of concurrent requests, background jobs, or manual SQL scripts.

### Why Do We Need Foreign Keys?
Foreign keys (`bookings.user_id -> users.id`, `bookings.event_id -> events.id`) enforce valid parent-child links inside PostgreSQL itself, ensuring no booking can ever reference a non-existent user or event even if application code has a bug or multiple clients write to the database.

### What Is Referential Integrity?
Referential integrity guarantees that every foreign-key value in a child table either matches an existing primary key in its parent table (or is `NULL` when nullable), and prevents parent updates or deletions from leaving dangling/orphaned child references.

### What Are Normalization and Denormalization?
- **Normalization** structures tables to eliminate redundant data and update anomalies (for example, keeping `name` and `email` only in `users`, and `venue` and `event_datetime` only in `events`, referenced by UUID from `bookings`).
- **Denormalization** intentionally duplicates selected attributes for read performance or historical snapshotting. Here, `bookings.total_price` is stored explicitly on each booking rather than recomputed from `tickets * events.ticket_price` so future event price changes never alter past booking receipts.

### Why Should Monetary Values Not Use Floating-Point Types?
Binary floating-point types (`FLOAT`, `DOUBLE PRECISION`) cannot represent many base-10 fractions (such as `0.10` or `49.99`) exactly, causing rounding drift in totals, taxes, and refunds. Fixed-precision `NUMERIC(10, 2)` / `NUMERIC(12, 2)` mapped to Python `Decimal` guarantees exact decimal arithmetic.

### What Happens If a Referenced Event Is Deleted, and Which Policy Should We Use?
- **`ON DELETE CASCADE`** would automatically delete every booking for that event, destroying user booking history, financial/audit trails, and ticket receipts.
- **`ON DELETE SET NULL`** would require nullable `event_id` and produce orphaned bookings detached from any event.
- **`ON DELETE RESTRICT` (chosen):** PostgreSQL rejects deleting an `Event` (or `User`) that has any row in `bookings`. Events without bookings can still be deleted cleanly, while events with historical bookings must be preserved (or soft-cancelled/archived at the service layer rather than hard-deleted).

### How Do Database Indexes Improve Query Performance?
B-tree indexes store sorted copies of indexed columns pointing to heap rows, turning `O(N)` sequential table scans into `O(log N)` tree lookups for equality predicates (`email`, `event_code`, `user_id`, `event_id`), range queries (`event_datetime`), and composite filter+sort patterns (`(category, event_datetime)`, `(user_id, booked_at)`).

### What Is the Write-Performance Cost of Indexes?
Every `INSERT`, `UPDATE` (on indexed columns), and `DELETE` must update each B-tree index in addition to the table heap, increasing write I/O, WAL generation, lock hold time, and storage overhead. Therefore indexes are added selectively to unique keys, foreign keys, and high-value query paths rather than every column.

### What Happens If Two Migrations Modify the Same Schema?
If two branches generate migrations from the same parent revision (`down_revision`), Alembic detects **multiple heads** and refuses to run `alembic upgrade head` ambiguously. Resolving this requires either running `alembic merge heads` (if changes are independent) or rebasing one migration's `down_revision` onto the other and resolving any conflicting column/table DDL before applying.
