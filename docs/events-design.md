# Event Management & Search Design Decisions

This document captures the Phase 5 event management API design, query/index choices, and critical thinking answers.

---

## 1. Implemented API Endpoints

| Method & Path | Access | Behavior |
|---|---|---|
| `POST /api/events` | Admin | Creates a new event; returns `201 Created`, or `409 Conflict` on duplicate `event_code`. |
| `GET /api/events` | Public | Returns paginated upcoming events (`event_datetime >= now` UTC) ordered chronologically. |
| `GET /api/events/search` | Public | Filters at the DB level by `name`, `venue`, `category`, `start_date`, `end_date`, `min_price`, `max_price`, with pagination. |
| `PUT /api/events/{id}` | Admin | Replaces event fields under a row lock (`FOR UPDATE`); checks `event_code` uniqueness. |
| `DELETE /api/events/{id}` | Admin | Deletes event only if zero bookings reference it; otherwise returns `409 Conflict`. |
| `POST /api/events/{id}/add-seats` | Admin | Validates `seats > 0` and atomically increments `available_seats` under a row lock. |

---

## 2. Critical Thinking & Design Decisions

### How Database Uniqueness Constraints Prevent Race Conditions
Application-level checks (`SELECT ... WHERE event_code = :code` before `INSERT`/`UPDATE`) are vulnerable to TOCTOU race conditions: two concurrent admin requests for `"EVT-100"` can both observe zero rows before either commits. PostgreSQL's unique index (`uq_events_event_code`) serializes uniqueness checks inside the storage engine so only one transaction can commit, while the second receives an `IntegrityError` that `EventService` translates cleanly into `409 Conflict`.

### Why Pagination Matters
Returning an unbounded `SELECT * FROM events` degrades database I/O, network bandwidth, API memory serialization, and frontend rendering time as the catalog grows—and opens an easy denial-of-service vector. Mandatory `page` and bounded `page_size` (`1 <= page_size <= 100`) keep query memory, latency, and payload sizes predictable.

### How Search Indexes Should Be Selected
Indexes should match actual query predicates and sort orders without over-indexing every column:
- `ix_events_event_datetime` accelerates upcoming event listing (`event_datetime >= now ORDER BY event_datetime ASC`) and date-range filters.
- `ix_events_category` and composite `ix_events_category_event_datetime` optimize category-filtered chronological listings.
- Note on substring search (`ILIKE '%term%'` on `name` and `venue`): standard B-tree indexes cannot accelerate leading-wildcard patterns; if catalog size grows large, PostgreSQL `pg_trgm` GIN indexes (`CREATE EXTENSION pg_trgm`) should be added for `name` and `venue`.

### How to Avoid SQL Injection
Never build SQL strings via f-strings or string concatenation with user input. Every query in `EventRepository` uses SQLAlchemy ORM expressions (`where(...)`, `.ilike(...)`), which compile to parameterized bound variables (`$1`, `$2`, ...). Additionally, `_escape_like()` escapes `%`, `_`, and `\` inside `ILIKE` patterns so user input cannot inject unintended wildcard patterns.

### How to Handle Timezone Differences
All timestamps are stored in PostgreSQL `TIMESTAMPTZ` (`DateTime(timezone=True)`). On input, `normalize_utc_datetime()` converts timezone-aware timestamps (e.g., `+05:30`) to UTC (`astimezone(UTC)`) and treats naive timestamps as UTC. Comparisons (`event_datetime >= datetime.now(UTC)` and `start_date`/`end_date`) therefore always compare consistent UTC instants regardless of client or server local timezone.

### Why Filtering Should Happen at the Database Level
Filtering and pagination in Python (loading all rows into memory first) wastes memory, breaks `LIMIT`/`OFFSET` pagination math, and prevents PostgreSQL from using indexes or query-planner optimizations. Pushing `WHERE`, `ORDER BY`, `COUNT(*)`, `OFFSET`, and `LIMIT` into SQL ensures only the requested page of rows crosses the wire.

### What Happens If an Admin Updates an Event While a User Is Booking It?
Without concurrency control, an admin `PUT /api/events/{id}` (especially overwriting `available_seats`) or `add-seats` running concurrently with a booking transaction could cause a **lost update** (overwriting a seat decrement) or let a user book at a stale price.
- `update_event` and `add_seats` acquire a row-level lock (`SELECT ... FOR UPDATE`) on the event row.
- In Phase 6, the booking transaction will also acquire `FOR UPDATE` on the event row, read the locked `ticket_price` and `available_seats`, decrement seats atomically, and snapshot `total_price` onto `bookings` so later price edits never alter completed bookings.

### What Should Happen When an Event Has Existing Bookings and an Admin Attempts Deletion?
Historical bookings represent financial and attendance records that must never be silently erased (`CASCADE`) or orphaned (`SET NULL`).
- The database enforces `FK ... ON DELETE RESTRICT`.
- `EventService.delete_event` checks `has_bookings()` (and catches `IntegrityError` as a concurrency backstop) and returns `409 Conflict`, preserving booking history while still allowing admins to delete unbooked draft/unused events.
