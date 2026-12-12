# Authentication, Authorization & Security Analysis

This document explains the Phase 4 authentication and RBAC implementation, answers the architectural security questions, and identifies production hardening measures.

---

## 1. Implemented Authentication & RBAC Flow

1. **Registration (`POST /api/auth/register`):**
   - Validates `name`, `email` (`EmailStr`), and `password` (minimum 8 non-whitespace characters) via `UserRegisterRequest`.
   - Normalizes email (`strip().lower()`), rejects duplicates with `409 Conflict`, hashes passwords with Argon2 (`pwdlib.PasswordHash.recommended()`), and unconditionally assigns `role = "user"` (caller-supplied `role` values are ignored).
   - Returns `201 Created` using `UserResponse`, which never includes `password_hash`.
2. **Login (`POST /api/auth/login`):**
   - Verifies email + password hash in constant-time via Argon2. Returns `401 Unauthorized` without revealing whether the email exists.
   - Issues an HS256-signed JWT (`sub` = user UUID, `role`, `iat`, `exp`) using `SECRET_KEY` from environment-backed `Settings`.
3. **Protected & Admin Routes:**
   - `get_current_user` (`app/api/deps.py`) validates `Authorization: Bearer <token>`, checks signature and `exp`, loads the user from PostgreSQL, and raises `401 Unauthorized` on missing, malformed, expired, or forged tokens.
   - `require_roles(UserRole.ADMIN)` (`AdminUserDep`) enforces role-based access control and returns `403 Forbidden` when a standard user accesses `/api/admin/status`.
4. **Controlled Admin Bootstrap:**
   - Admins cannot self-register. Admin accounts are provisioned server-side via `bootstrap_admin()` / `python -m app.cli.bootstrap_admin`.

---

## 2. Critical Thinking: Security Concepts

### Authentication vs. Authorization
- **Authentication (AuthN):** Verifies *who* the caller is (email + password verification at login, or validating a signed Bearer JWT on subsequent requests). Failure returns `401 Unauthorized`.
- **Authorization (AuthZ):** Verifies *what* an authenticated caller is permitted to do (checking `current_user.role == "admin"` or resource ownership). Failure returns `403 Forbidden`.

### JWT vs. Session-Based Authentication
- **JWT (Stateless):** Server signs claims (`sub`, `role`, `exp`); clients send `Authorization: Bearer <token>`. Easy horizontal scaling across API instances and works cleanly for SPAs and mobile clients without shared session storage. Trade-off: tokens cannot be invalidated before `exp` without extra state.
- **Server-Side Sessions (Stateful):** Server stores session state in Redis/PostgreSQL and sets an `HttpOnly` session cookie. Instant server-side revocation and smaller cookies, at the cost of a session store lookup on every request and CSRF protection requirements.

### Password Hashing vs. Encryption
- **Hashing (Argon2):** One-way mathematical transformation with per-password random salt and memory-hard cost factors. Even if the `users` table is leaked, plaintext passwords cannot be decrypted.
- **Encryption (AES, etc.):** Two-way reversible transformation using a key. Never appropriate for user passwords because anyone with the decryption key can recover every user's password.

### Why JWT Signing Is Not Encryption
An HS256 JWT is Base64URL-encoded JSON (`header.payload.signature`), **not** encrypted. Anyone who intercepts the token can decode the payload and read `sub`, `role`, and `exp`. The HMAC signature only guarantees **integrity and authenticity** (that the server issued the token and nobody tampered with it). Therefore, sensitive data (passwords, PII secrets) must never be placed in JWT claims.

### What Happens If a JWT Is Stolen?
Anyone possessing a valid, unexpired JWT can impersonate that user until the token expires (`exp`). Because JWT verification is stateless, changing the user's password or logging out on the client does not automatically invalidate an already-issued token unless revocation/rotation mechanisms are added.

### What Is Token Expiration?
`exp` (Expiration Time) bounds the damage window of a leaked token. Short-lived access tokens (e.g., 15–30 minutes) limit how long a stolen token remains usable and force periodic re-authentication or refresh token checks.

### How Would Token Revocation Work?
Common strategies to revoke JWTs before `exp`:
1. **Token Blocklist / Denylist (Redis):** Include a unique `jti` (JWT ID) claim in each token; on logout or compromise, store `jti` in Redis with TTL = remaining token lifetime and reject tokens whose `jti` is in the denylist.
2. **Token Version / Password-Changed Timestamp:** Store `token_version` (or `password_changed_at`) on `users`; embed it in the JWT and reject tokens whose version doesn't match the database row.
3. **Short Access Token + Revocable Refresh Token:** Keep access tokens very short-lived (5–15 min) and store hashed refresh tokens in PostgreSQL/Redis so sessions can be revoked immediately.

### Why Should Admin Roles Not Be User-Controlled?
Allowing `role` in a public registration or profile-update payload causes **mass assignment / privilege escalation**: any attacker can send `{"role": "admin"}` in a raw HTTP request (bypassing frontend UI) and gain full administrative control. Role assignment must happen exclusively server-side via trusted bootstrap or admin-only workflows.

### How Can Broken Access Control Occur?
- Trusting client-supplied `role` or `user_id` fields without checking `current_user`.
- Enforcing access checks only in the React frontend instead of backend dependencies.
- Missing object-level ownership checks (IDOR — e.g., letting user A view or cancel `/api/bookings/{booking_id}` belonging to user B).
- Using `get_current_user` (authentication) when an endpoint actually requires `AdminUserDep` (authorization).

---

## 3. Current Security Limitations & Production Hardening

While Phase 4 establishes solid core authentication and RBAC, a production deployment should additionally include:
1. **Rate Limiting & Brute-Force Protection:** Throttle `/api/auth/login` and `/api/auth/register` (e.g., per-IP and per-account backoff) to prevent credential stuffing.
2. **HTTPS / TLS Everywhere:** Enforce HTTPS in production so Bearer tokens and login credentials cannot be sniffed in transit.
3. **Token Revocation & Refresh Tokens:** Implement short-lived access tokens paired with revocable refresh tokens (or `jti` denylist / `token_version`) for immediate logout and password-reset invalidation.
4. **`HttpOnly; Secure; SameSite` Cookie Storage (or Strict XSS Hardening):** If storing tokens in `localStorage` on the frontend, any XSS vulnerability can exfiltrate the JWT; using `HttpOnly` cookies (with CSRF protection) mitigates token theft via JS.
5. **Secret Management & Rotation:** Provision `SECRET_KEY` via a secrets manager (AWS Secrets Manager, Vault, etc.) with sufficient entropy (>= 256 bits) and never reuse dev defaults.
6. **Audit Logging & Account Lockout / Email Verification:** Log failed logins, admin actions, and require email verification + password reset flows before production launch.
