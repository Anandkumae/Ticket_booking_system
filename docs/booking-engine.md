# Transactional Ticket Booking Engine & Concurrency Control

This document explains the Phase 6 concurrency-safe booking implementation (`POST /api/events/{id}/book`), PostgreSQL transaction mechanics, alternative locking strategies, and all critical thinking topics.

---

## 1. Atomic Booking Flow

1. **Input validation (`BookingCreateRequest`):**
   - `tickets: StrictInt = Field(ge=1)` ensures only positive integers are accepted (rejecting `0`, negative values, floats/decimals like `1.5` or `2.0`, strings, and booleans with `422`).
2. **Single PostgreSQL transaction (`BookingService.book_tickets`):**
   - Executes an **atomic conditional `UPDATE`** inside `BookingRepository.reserve_seats_atomically`:
     ```sql
     UPDATE events
     SET available_seats = available_seats - :tickets
     WHERE id = :event_id
       AND event_datetime > :now
       AND available_seats >= :tickets
     RETURNING ticket_price;
     ```
   - If the conditional `UPDATE` returns a price:
     - Calculates `total_price = (ticket_price * tickets).quantize(Decimal("0.01"))`.
     - Inserts the `Booking` row (`status = 'confirmed'`) in the **same uncommitted transaction**.
     - Commits once (`db.commit()`). Any failure before commit triggers `db.rollback()`, restoring `available_seats`.
   - If the conditional `UPDATE` matches `0` rows (`RETURNING` is `None`):
     - Reads the event row (`get_event`), rolls back, and maps to `404 Not Found` (missing event), `400 Bad Request` (past/started event), or `409 Conflict` (insufficient seats).

---

## 2. Critical Thinking: Concurrency & Transactions

### What Is a Race Condition?
A race condition occurs when the correctness of an operation depends on the relative timing or interleaving of concurrent requests. In ticket booking, a classic **check-then-act (TOCTOU)** race condition happens when Request A and Request B both read `available_seats = 5`, both check `5 >= 4` in Python, and both proceed to book 4 seats—overselling the event to `-3` seats (or violating `CHECK (available_seats >= 0)`).

### What Is a Lost Update?
A lost update happens when two transactions read the same initial value (`available_seats = 5`), compute new values independently in application memory (`5 - 2 = 3` and `5 - 1 = 4`), and overwrite each other (`UPDATE events SET available_seats = 4`). One reservation's seat deduction is silently erased.

### What Is Pessimistic Locking?
Pessimistic locking assumes conflicts are likely and acquires an exclusive database row lock *before* modifying data (for example, `SELECT ... FROM events WHERE id = :id FOR UPDATE`). Any other transaction attempting to lock or update that row blocks until the lock holder commits or rolls back.
- **Pros:** Zero retry boilerplate in application code; deterministic under high contention (flash sales).
- **Cons:** Holds row locks longer across the transaction lifetime, reducing throughput if slow work happens while holding the lock.

### What Is Optimistic Locking?
Optimistic locking assumes conflicts are rare, avoids locking during reads, and verifies on write (usually via a `version` column: `UPDATE events SET available_seats = ..., version = version + 1 WHERE id = :id AND version = :expected_version`). If 0 rows update, a concurrent writer won and the application must retry or fail.
- **Pros:** High read concurrency with no lock wait during reads.
- **Cons:** Under hot-row contention (many users booking the same popular concert simultaneously), many transactions fail version checks and must retry in a loop, wasting DB work.

### What Does `SELECT FOR UPDATE` Do?
`SELECT ... FOR UPDATE` locks the selected rows with an exclusive row-level write lock for the duration of the current transaction. Concurrent transactions trying to `SELECT ... FOR UPDATE`, `UPDATE`, or `DELETE` those rows wait until the transaction commits or rolls back, then read the freshly committed values.

### What Is Transaction Isolation?
Transaction isolation controls whether and when changes made by one concurrent transaction become visible to other concurrent transactions (trading concurrency throughput against anomalies like dirty reads, non-repeatable reads, phantom reads, and write skew).

### What Is `READ COMMITTED`?
`READ COMMITTED` (PostgreSQL's default isolation level) guarantees a statement only sees data committed before that statement began (no dirty reads). Importantly, when an `UPDATE` statement waits on a row lock held by another transaction in `READ COMMITTED`, once the first transaction commits, PostgreSQL **re-evaluates the `WHERE` predicate against the newly committed row version**. That is why our atomic conditional `UPDATE ... WHERE available_seats >= :tickets` safely prevents overselling without separate locking statements.

### What Is `SERIALIZABLE`?
`SERIALIZABLE` is the strictest isolation level: concurrent transactions behave as if executed one after another sequentially. PostgreSQL implements this using Serializable Snapshot Isolation (SSI), detecting read-write dependency cycles and aborting conflicting transactions with `SerializationFailure` (`SQLSTATE 40001`), requiring application-level retry loops.

### Why Is a Database Transaction Essential Here?
Booking involves two coupled state mutations: decrementing `events.available_seats` and inserting a row in `bookings`. Wrapping both in one ACID database transaction guarantees **all-or-nothing atomicity**—there is never a state where seats are consumed without a booking or a booking exists without seats being deducted.

### What Happens If the Server Crashes After Inventory Is Decreased but Before Booking Is Inserted?
Because `UPDATE events` and `INSERT INTO bookings` occur inside a single uncommitted transaction (`autocommit=False`), if the FastAPI process crashes or loses its DB connection before `COMMIT`, PostgreSQL automatically aborts and **rolls back** the uncommitted transaction. `available_seats` immediately reverts to its prior value, leaving zero partial records.

### What Happens If Two Requests Book the Same Event Simultaneously?
Example: `available_seats = 5`, User A requests `4` seats, User B requests `4` seats concurrently:
1. Both issue `UPDATE events SET available_seats = available_seats - 4 WHERE ... AND available_seats >= 4 RETURNING ticket_price`.
2. PostgreSQL serializes row locks on that `events` row: Transaction A acquires the lock first, decrements `available_seats` from `5` to `1`, inserts its `Booking` for 4 seats, and commits.
3. Transaction B waits for the lock, then PostgreSQL re-evaluates `available_seats >= 4` against the newly committed `available_seats = 1`.
4. `1 >= 4` is false, so Transaction B updates `0` rows, receives `None`, rolls back, and returns `409 Conflict`.

---

## 3. Strategy Comparison & Justification

| Strategy | Oversell Safe? | Retry Loop Needed? | Contention Behavior | Choice |
|---|---|---|---|---|
| Unprotected read-check-write | **No** (race condition) | N/A | Fails under concurrency | Rejected |
| Optimistic locking (`version`) | Yes | Yes | High retry churn on hot events | Not chosen |
| `SERIALIZABLE` isolation | Yes | Yes (`40001` retries) | Aborts concurrent writers | Not chosen |
| `SELECT ... FOR UPDATE` + update | Yes | No | Clean serialization; 2 round-trips | Viable |
| **Atomic conditional `UPDATE ... RETURNING` in 1 TX** | **Yes** | **No** | **Single round-trip row lock + predicate re-check** | **Implemented** |

Combining an **atomic conditional `UPDATE ... RETURNING`** with **single-transaction `INSERT INTO bookings`** under PostgreSQL `READ COMMITTED` eliminates the read-check-write window, avoids application retry loops, preserves `CHECK (available_seats >= 0)`, and keeps the lock hold time as short as possible.
