from datetime import UTC, datetime, timedelta
from decimal import Decimal

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import event as sa_event
from sqlalchemy.orm import Session

from app.api.deps import get_event_service
from app.core.config import Settings, get_settings
from app.main import create_app
from app.models import Booking, Event, User
from app.services.auth_service import bootstrap_admin


def test_production_rejects_default_or_short_secret_key() -> None:
    """Production settings reject placeholder secrets, short keys, and debug=True."""
    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            secret_key="change-this-in-production-use-a-long-random-secret",
            _env_file=None,  # type: ignore[call-arg]
        )

    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            secret_key="too-short-secret",
            _env_file=None,  # type: ignore[call-arg]
        )

    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            secret_key="a-very-strong-random-production-secret-key-64bytes!",
            debug=True,
            _env_file=None,  # type: ignore[call-arg]
        )

    valid_prod = Settings(
        app_env="production",
        secret_key="a-very-strong-random-production-secret-key-64bytes!",
        debug=False,
        _env_file=None,  # type: ignore[call-arg]
    )
    assert valid_prod.app_env == "production"


def test_token_without_exp_claim_rejected(client: TestClient) -> None:
    """JWTs missing an exp claim are rejected even when signed with the valid secret."""
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "No Exp User",
            "email": "noexp@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    user_id = reg.json()["id"]
    settings = get_settings()

    never_expiring_token = jwt.encode(
        {"sub": user_id, "role": "user"},
        settings.secret_key,
        algorithm=settings.algorithm,
    )
    resp = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {never_expiring_token}"},
    )
    assert resp.status_code == 401


def test_sql_injection_and_wildcard_payloads_safe_in_event_search(
    client: TestClient, db_session: Session
) -> None:
    """SQL injection and wildcard payloads are safely parameterized in event search."""
    bootstrap_admin(
        db=db_session,
        name="Sec Admin",
        email="secadmin@example.com",
        password="AdminPassword123!",
    )
    login = client.post(
        "/api/auth/login",
        json={"email": "secadmin@example.com", "password": "AdminPassword123!"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    created = client.post(
        "/api/events",
        json={
            "event_code": "SEC-EVT-1",
            "name": "Jazz 100% Live",
            "venue": "Blue Hall",
            "category": "Music",
            "event_datetime": (datetime.now(UTC) + timedelta(days=5)).isoformat(),
            "ticket_price": "40.00",
            "available_seats": 10,
        },
        headers=headers,
    )
    assert created.status_code == 201

    sqli = client.get(
        "/api/events/search",
        params={"name": "' OR '1'='1'; DROP TABLE events; --"},
    )
    assert sqli.status_code == 200
    assert sqli.json()["total"] == 0

    # '%' wildcard must match literally, not act as a match-all wildcard.
    literal_percent = client.get("/api/events/search", params={"venue": "%"})
    assert literal_percent.status_code == 200
    assert literal_percent.json()["total"] == 0

    # Table still intact and queryable.
    still_there = client.get("/api/events")
    assert still_there.status_code == 200
    assert still_there.json()["total"] == 1


def test_search_rejects_oversized_filter_strings(client: TestClient) -> None:
    """Oversized search filter strings are rejected with 422."""
    resp = client.get("/api/events/search", params={"name": "x" * 201})
    assert resp.status_code == 422


def test_cors_preflight_restricts_origins_methods_and_headers(
    client: TestClient,
) -> None:
    """CORS allows configured origins with explicit methods/headers and blocks unknown origins."""
    allowed = client.options(
        "/api/events",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization,Content-Type",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert allowed.headers.get("access-control-allow-credentials") is None
    assert "DELETE" in allowed.headers.get("access-control-allow-methods", "")

    disallowed = client.options(
        "/api/events",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "access-control-allow-origin" not in disallowed.headers


def test_unhandled_exception_returns_sanitized_500_json() -> None:
    """Unhandled exceptions return sanitized 500 JSON without leaking internal details."""

    class _ExplodingEventService:
        def list_upcoming_events(self, *, page: int, page_size: int):
            raise RuntimeError("Sensitive internal database host=10.0.0.5 leaked")

    test_app = create_app()
    test_app.dependency_overrides[get_event_service] = lambda: _ExplodingEventService()

    with TestClient(test_app, raise_server_exceptions=False) as local_client:
        resp = local_client.get("/api/events")

    assert resp.status_code == 500
    assert resp.json() == {"detail": "Internal server error"}
    assert "10.0.0.5" not in resp.text


def test_my_bookings_avoids_n_plus_one_queries(
    client: TestClient, db_session: Session
) -> None:
    """GET /api/bookings/my loads 10 bookings across 10 events without N+1 queries."""
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Perf User",
            "email": "perfuser@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/auth/login",
        json={"email": "perfuser@example.com", "password": "StrongPassword123!"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    user = db_session.query(User).filter(User.email == "perfuser@example.com").one()
    events = [
        Event(
            event_code=f"PERF-EVT-{i}",
            name=f"Perf Event {i}",
            venue=f"Hall {i}",
            category="Music",
            event_datetime=datetime.now(UTC) + timedelta(days=i + 1),
            ticket_price=Decimal("25.00"),
            available_seats=50,
        )
        for i in range(10)
    ]
    db_session.add_all(events)
    db_session.flush()

    db_session.add_all(
        [
            Booking(
                user_id=user.id,
                event_id=ev.id,
                tickets=1,
                total_price=Decimal("25.00"),
            )
            for ev in events
        ]
    )
    db_session.commit()

    executed_sql: list[str] = []

    def _count_queries(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            executed_sql.append(statement)

    engine = db_session.get_bind()
    sa_event.listen(engine, "before_cursor_execute", _count_queries)
    try:
        resp = client.get("/api/bookings/my", headers=headers)
    finally:
        sa_event.remove(engine, "before_cursor_execute", _count_queries)

    assert resp.status_code == 200
    assert resp.json()["total"] == 10
    # 1 user lookup (get_current_user) + 1 count + 1 joinedload select = 3 queries total.
    assert len(executed_sql) <= 3
