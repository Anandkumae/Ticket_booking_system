# Booking Cancellation & Inventory Restoration Design

This document details the Phase 7 cancellation transaction design (`POST /api/bookings/{id}/cancel`) and answers the critical thinking questions.

---

## 1. Transactional Design

`BookingService.cancel_booking` executes both state transitions inside **one PostgreSQL ACID transaction**:

1. **Conditional status transition (`BookingRepository.transition_booking_to_cancelled`):**
   ```sql
   UPDATE bookings
   SET status = 'cancelled'
   WHERE id = :booking_id
     AND user_id = :user_id
     AND status = 'confirmed'
   RETURNING *;
   ```
   - Enforces existence, ownership (`user_id`), and state transition (`confirmed -> cancelled`) atomically under a PostgreSQL row lock.
   - If `0` rows match, the service rolls back and inspects the booking row to return:
     - `404 Not Found` if missing,
     - `403 Forbidden` if owned by a different user,
     - `409 Conflict` if already cancelled.
2. **Conditional seat restoration (`BookingRepository.restore_event_seats`):**
   ```sql
   UPDATE events
   SET available_seats = available_seats + :tickets
   WHERE id = :event_id
     AND event_datetime > :now
   RETURNING id;
   ```
   - Restores seats **only** if `transition_booking_to_cancelled` succeeded AND the event has not yet started (`event_datetime > now`).
   - If the event has already started or passed (`RETURNING` is `None`), `db.rollback()` reverts `bookings.status` back to `'confirmed'` and returns `400 Bad Request`.
3. **Commit or Rollback:**
   - Only when both updates succeed does `db.commit()` persist the cancellation and seat restoration together; any exception triggers `db.rollback()`.

---

## 2. Critical Thinking Answers

### Why Is Soft Cancellation Preferable to Deleting a Booking?
Keeping cancelled bookings (`status = 'cancelled'`) preserves complete audit trails, user booking history, financial reconciliation records, and dispute evidence. Deleting rows destroys proof that a reservation ever existed and complicates analytics, refund tracking, and foreign-key integrity.

### How Can Repeated Requests Cause Duplicate Inventory Restoration?
If cancellation checks `if booking.status == "confirmed"` in Python and then updates `status` and increments `available_seats` without row-level serialization, two simultaneous requests (e.g., double-click or retry) can both read `status == "confirmed"`, both restore `+tickets`, and inflate `available_seats` beyond the venue's true capacity.

### Why Should Cancellation Use a Transaction?
Cancellation updates two separate tables (`bookings.status` and `events.available_seats`). A transaction guarantees all-or-nothing atomicity: a booking is never marked `'cancelled'` without seats being restored, and seats are never restored while the booking remains `'confirmed'`.

### How Do You Prevent Two Concurrent Cancellations?
By using an atomic conditional `UPDATE bookings SET status = 'cancelled' WHERE id = :id AND user_id = :user_id AND status = 'confirmed'` (or `SELECT ... FOR UPDATE`). PostgreSQL locks the `bookings` row for the first transaction; the second waits until the first commits, re-evaluates `WHERE status = 'confirmed'` against the newly committed `'cancelled'` row under `READ COMMITTED`, matches `0` rows, and aborts without touching `events.available_seats`.

### What Happens If the Event Is Deleted?
Because `bookings.event_id` uses `FOREIGN KEY ... ON DELETE RESTRICT`, PostgreSQL prevents deleting any event that has bookings (confirmed or cancelled). Therefore, a booking's `event_id` always points to a valid `events` row.

### How Would You Implement Idempotent Cancellation?
There are two common approaches:
1. **Strict state-transition rejection (implemented here):** Repeated `POST /api/bookings/{id}/cancel` returns `409 Conflict` so clients immediately know the booking was already cancelled (matching the requirement: *"Repeated cancellation must be rejected"*).
2. **Idempotent-safe API variant:** Returning `200 OK` with the existing `cancelled` booking when `status == 'cancelled'` (while **never** restoring seats again, because the `WHERE status = 'confirmed'` guard still transitions only once), or requiring an `Idempotency-Key` header stored in an idempotency table.

### What Should the API Return If a Booking Is Already Cancelled?
`409 Conflict` with a clear error message (`"Booking is already cancelled"`), accurately signaling a resource-state conflict without modifying booking state or inventory.
