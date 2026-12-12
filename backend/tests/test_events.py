import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Booking, Event, User
from app.services.auth_service import bootstrap_admin


def _auth_headers(client: TestClient, *, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create_admin_headers(client: TestClient, db_session: Session) -> dict[str, str]:
    bootstrap_admin(
        db=db_session,
        name="Event Admin",
        email="eventadmin@example.com",
        password="AdminPassword123!",
    )
    return _auth_headers(client, email="eventadmin@example.com", password="AdminPassword123!")


def _create_user_headers(client: TestClient) -> dict[str, str]:
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Regular User",
            "email": "regularuser@example.com",
            "password": "UserPassword123!",
        },
    )
    assert reg.status_code == 201
    return _auth_headers(client, email="regularuser@example.com", password="UserPassword123!")


def _event_payload(
    *,
    event_code: str = "EVT-100",
    name: str = "Jazz Night",
    venue: str = "Blue Note Hall",
    description: str | None = None,
    city: str | None = None,
    category: str = "Music",
    days_ahead: int = 10,
    ticket_price: str = "50.00",
    total_capacity: int | None = None,
    available_seats: int = 100,
) -> dict[str, object]:
    dt = (datetime.now(UTC) + timedelta(days=days_ahead)).isoformat()
    payload: dict[str, object] = {
        "event_code": event_code,
        "name": name,
        "venue": venue,
        "category": category,
        "event_datetime": dt,
        "ticket_price": ticket_price,
        "available_seats": available_seats,
    }
    if description is not None:
        payload["description"] = description
    if city is not None:
        payload["city"] = city
    if total_capacity is not None:
        payload["total_capacity"] = total_capacity
    return payload


def test_admin_creates_event_success(client: TestClient, db_session: Session) -> None:
    """Admin can create an event and receives 201 with persisted fields."""
    headers = _create_admin_headers(client, db_session)
    response = client.post("/api/events", json=_event_payload(), headers=headers)

    assert response.status_code == 201
    data = response.json()
    assert data["event_code"] == "EVT-100"
    assert data["name"] == "Jazz Night"
    assert data["venue"] == "Blue Note Hall"
    assert data["category"] == "Music"
    assert Decimal(str(data["ticket_price"])) == Decimal("50.00")
    assert data["available_seats"] == 100
    assert "id" in data

    detail = client.get(f"/api/events/{data['id']}")
    assert detail.status_code == 200
    assert detail.json()["event_code"] == "EVT-100"


def test_normal_user_cannot_create_event(client: TestClient) -> None:
    """Normal user receives 403 Forbidden when attempting to create an event."""
    headers = _create_user_headers(client)
    response = client.post("/api/events", json=_event_payload(), headers=headers)
    assert response.status_code == 403


def test_duplicate_event_code_rejected(client: TestClient, db_session: Session) -> None:
    """Creating a second event with the same event_code returns 409 Conflict."""
    headers = _create_admin_headers(client, db_session)
    first = client.post("/api/events", json=_event_payload(event_code="DUP-CODE"), headers=headers)
    assert first.status_code == 201

    second = client.post(
        "/api/events",
        json=_event_payload(event_code="DUP-CODE", name="Other Show"),
        headers=headers,
    )
    assert second.status_code == 409


def test_invalid_event_data_rejected(client: TestClient, db_session: Session) -> None:
    """Negative price, negative seats, and blank strings are rejected with 422."""
    headers = _create_admin_headers(client, db_session)

    neg_price = client.post(
        "/api/events",
        json=_event_payload(event_code="BAD-1", ticket_price="-5.00"),
        headers=headers,
    )
    assert neg_price.status_code == 422

    neg_seats = client.post(
        "/api/events",
        json=_event_payload(event_code="BAD-2", available_seats=-1),
        headers=headers,
    )
    assert neg_seats.status_code == 422

    blank_name = client.post(
        "/api/events",
        json=_event_payload(event_code="BAD-3", name="   "),
        headers=headers,
    )
    assert blank_name.status_code == 422


def test_event_updates_successfully(client: TestClient, db_session: Session) -> None:
    """Admin can update an existing event via PUT /api/events/{id}."""
    headers = _create_admin_headers(client, db_session)
    created = client.post("/api/events", json=_event_payload(event_code="UPD-1"), headers=headers)
    event_id = created.json()["id"]

    updated_payload = _event_payload(
        event_code="UPD-1-REV",
        name="Jazz Night Deluxe",
        venue="Symphony Center",
        category="Concert",
        ticket_price="75.50",
        available_seats=150,
    )
    response = client.put(f"/api/events/{event_id}", json=updated_payload, headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["event_code"] == "UPD-1-REV"
    assert data["name"] == "Jazz Night Deluxe"
    assert data["venue"] == "Symphony Center"
    assert data["category"] == "Concert"
    assert Decimal(str(data["ticket_price"])) == Decimal("75.50")
    assert data["available_seats"] == 150


def test_duplicate_code_during_update_rejected(
    client: TestClient, db_session: Session
) -> None:
    """Updating an event to another event's code returns 409 Conflict."""
    headers = _create_admin_headers(client, db_session)
    e1 = client.post("/api/events", json=_event_payload(event_code="CODE-A"), headers=headers)
    e2 = client.post("/api/events", json=_event_payload(event_code="CODE-B"), headers=headers)
    e2_id = e2.json()["id"]
    assert e1.status_code == 201

    response = client.put(
        f"/api/events/{e2_id}",
        json=_event_payload(event_code="CODE-A"),
        headers=headers,
    )
    assert response.status_code == 409


def test_nonexistent_event_returns_404(client: TestClient, db_session: Session) -> None:
    """Updating, deleting, or adding seats to a missing event returns 404 Not Found."""
    headers = _create_admin_headers(client, db_session)
    missing_id = str(uuid.uuid4())

    put_resp = client.put(
        f"/api/events/{missing_id}",
        json=_event_payload(event_code="MISS-1"),
        headers=headers,
    )
    assert put_resp.status_code == 404

    del_resp = client.delete(f"/api/events/{missing_id}", headers=headers)
    assert del_resp.status_code == 404

    get_resp = client.get(f"/api/events/{missing_id}")
    assert get_resp.status_code == 404

    seats_resp = client.post(
        f"/api/events/{missing_id}/add-seats",
        json={"seats": 10},
        headers=headers,
    )
    assert seats_resp.status_code == 404


def test_list_upcoming_events_paginated_excludes_past(
    client: TestClient, db_session: Session
) -> None:
    """GET /api/events returns only upcoming events with pagination metadata."""
    headers = _create_admin_headers(client, db_session)
    past_event = Event(
        event_code="PAST-1",
        name="Old Concert",
        venue="Old Hall",
        category="Music",
        event_datetime=datetime.now(UTC) - timedelta(days=2),
        ticket_price=Decimal("20.00"),
        available_seats=10,
    )
    db_session.add(past_event)
    db_session.commit()

    for idx in range(3):
        resp = client.post(
            "/api/events",
            json=_event_payload(
                event_code=f"UP-{idx}",
                name=f"Upcoming {idx}",
                days_ahead=idx + 1,
            ),
            headers=headers,
        )
        assert resp.status_code == 201

    page_1 = client.get("/api/events?page=1&page_size=2")
    assert page_1.status_code == 200
    body_1 = page_1.json()
    assert body_1["total"] == 3
    assert body_1["page"] == 1
    assert body_1["page_size"] == 2
    assert body_1["total_pages"] == 2
    assert len(body_1["items"]) == 2
    assert [item["event_code"] for item in body_1["items"]] == ["UP-0", "UP-1"]

    page_2 = client.get("/api/events?page=2&page_size=2")
    assert page_2.status_code == 200
    assert [item["event_code"] for item in page_2.json()["items"]] == ["UP-2"]


def _seed_searchable_events(client: TestClient, headers: dict[str, str]) -> None:
    events = [
        _event_payload(
            event_code="SRCH-1",
            name="Rock Legends Tour",
            venue="Madison Arena",
            category="Music",
            days_ahead=5,
            ticket_price="120.00",
        ),
        _event_payload(
            event_code="SRCH-2",
            name="AI Builders Summit",
            venue="Tech Convention Center",
            category="Conference",
            days_ahead=15,
            ticket_price="250.00",
        ),
        _event_payload(
            event_code="SRCH-3",
            name="Indie Acoustic Evening",
            venue="Madison Lounge",
            category="Music",
            days_ahead=25,
            ticket_price="45.00",
        ),
    ]
    for payload in events:
        assert client.post("/api/events", json=payload, headers=headers).status_code == 201


def test_event_search_filters(client: TestClient, db_session: Session) -> None:
    """Search supports name, venue, category, date range, price range, and combined filters."""
    headers = _create_admin_headers(client, db_session)
    _seed_searchable_events(client, headers)

    # By name
    by_name = client.get("/api/events/search", params={"name": "rock"})
    assert by_name.status_code == 200
    assert [e["event_code"] for e in by_name.json()["items"]] == ["SRCH-1"]

    # By venue
    by_venue = client.get("/api/events/search", params={"venue": "madison"})
    assert by_venue.status_code == 200
    assert {e["event_code"] for e in by_venue.json()["items"]} == {"SRCH-1", "SRCH-3"}

    # By category
    by_category = client.get("/api/events/search", params={"category": "conference"})
    assert by_category.status_code == 200
    assert [e["event_code"] for e in by_category.json()["items"]] == ["SRCH-2"]

    # By date range
    now = datetime.now(UTC)
    by_date = client.get(
        "/api/events/search",
        params={
            "start_date": (now + timedelta(days=10)).isoformat(),
            "end_date": (now + timedelta(days=20)).isoformat(),
        },
    )
    assert by_date.status_code == 200
    assert [e["event_code"] for e in by_date.json()["items"]] == ["SRCH-2"]

    # By price range
    by_price = client.get(
        "/api/events/search",
        params={"min_price": "40.00", "max_price": "130.00"},
    )
    assert by_price.status_code == 200
    assert {e["event_code"] for e in by_price.json()["items"]} == {"SRCH-1", "SRCH-3"}

    # Multiple filters together
    combined = client.get(
        "/api/events/search",
        params={
            "venue": "madison",
            "category": "Music",
            "max_price": "100.00",
        },
    )
    assert combined.status_code == 200
    assert [e["event_code"] for e in combined.json()["items"]] == ["SRCH-3"]


def test_add_seats_as_admin_and_reject_negative(
    client: TestClient, db_session: Session
) -> None:
    """Admin can add positive seats; normal users and negative/zero seats are rejected."""
    admin_headers = _create_admin_headers(client, db_session)
    user_headers = _create_user_headers(client)

    created = client.post(
        "/api/events",
        json=_event_payload(event_code="SEATS-1", available_seats=50),
        headers=admin_headers,
    )
    event_id = created.json()["id"]

    user_attempt = client.post(
        f"/api/events/{event_id}/add-seats",
        json={"seats": 10},
        headers=user_headers,
    )
    assert user_attempt.status_code == 403

    neg_attempt = client.post(
        f"/api/events/{event_id}/add-seats",
        json={"seats": -5},
        headers=admin_headers,
    )
    assert neg_attempt.status_code == 422

    zero_attempt = client.post(
        f"/api/events/{event_id}/add-seats",
        json={"seats": 0},
        headers=admin_headers,
    )
    assert zero_attempt.status_code == 422

    ok_resp = client.post(
        f"/api/events/{event_id}/add-seats",
        json={"seats": 25},
        headers=admin_headers,
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["available_seats"] == 75


def test_delete_event_preserves_historical_bookings(
    client: TestClient, db_session: Session
) -> None:
    """Events without bookings can be deleted; events with bookings return 409 Conflict."""
    admin_headers = _create_admin_headers(client, db_session)

    empty_event = client.post(
        "/api/events",
        json=_event_payload(event_code="DEL-EMPTY"),
        headers=admin_headers,
    )
    empty_id = empty_event.json()["id"]
    assert client.delete(f"/api/events/{empty_id}", headers=admin_headers).status_code == 204

    booked_event = client.post(
        "/api/events",
        json=_event_payload(event_code="DEL-BOOKED"),
        headers=admin_headers,
    )
    booked_id = booked_event.json()["id"]

    user = User(
        name="Booker",
        email="booker@example.com",
        password_hash="placeholder",
    )
    db_session.add(user)
    db_session.flush()

    db_session.add(
        Booking(
            user_id=user.id,
            event_id=uuid.UUID(booked_id),
            tickets=2,
            total_price=Decimal("100.00"),
        )
    )
    db_session.commit()

    delete_booked = client.delete(f"/api/events/{booked_id}", headers=admin_headers)
    assert delete_booked.status_code == 409


def test_event_creation_with_new_fields(client: TestClient, db_session: Session) -> None:
    """Admin can create an event with description, city, and total_capacity."""
    headers = _create_admin_headers(client, db_session)
    payload = _event_payload(event_code="NEW-FIELDS")
    payload["description"] = "A wonderful evening of music under the stars."
    payload["city"] = "Mumbai"
    payload["total_capacity"] = 200

    response = client.post("/api/events", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()
    assert data["description"] == "A wonderful evening of music under the stars."
    assert data["city"] == "Mumbai"
    assert data["total_capacity"] == 200
    assert data["available_seats"] == 100


def test_event_retrieval_includes_new_fields(client: TestClient, db_session: Session) -> None:
    """GET /api/events/{id} returns description, city, and total_capacity."""
    headers = _create_admin_headers(client, db_session)
    payload = _event_payload(event_code="RETRIEVE-1")
    payload["description"] = "Tech conference on AI and startups."
    payload["city"] = "Bengaluru"
    payload["total_capacity"] = 500
    created = client.post("/api/events", json=payload, headers=headers)
    assert created.status_code == 201
    event_id = created.json()["id"]

    detail = client.get(f"/api/events/{event_id}")
    assert detail.status_code == 200
    data = detail.json()
    assert data["description"] == "Tech conference on AI and startups."
    assert data["city"] == "Bengaluru"
    assert data["total_capacity"] == 500


def test_event_creation_without_optional_fields(client: TestClient, db_session: Session) -> None:
    """Events can be created without description, city, or total_capacity (nullable)."""
    headers = _create_admin_headers(client, db_session)
    response = client.post("/api/events", json=_event_payload(event_code="OPT-1"), headers=headers)
    assert response.status_code == 201
    data = response.json()
    assert data["description"] is None
    assert data["city"] is None
    assert data["total_capacity"] is None


def test_event_update_with_new_fields(client: TestClient, db_session: Session) -> None:
    """Admin can update description, city, and total_capacity via PUT."""
    headers = _create_admin_headers(client, db_session)
    created = client.post(
        "/api/events", json=_event_payload(event_code="UPDATE-NEW"), headers=headers
    )
    event_id = created.json()["id"]

    updated_payload = _event_payload(
        event_code="UPDATE-NEW-REV",
        description="Updated description.",
        city="Pune",
        total_capacity=300,
        available_seats=150,
    )
    response = client.put(f"/api/events/{event_id}", json=updated_payload, headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["description"] == "Updated description."
    assert data["city"] == "Pune"
    assert data["total_capacity"] == 300


def test_event_search_by_city(client: TestClient, db_session: Session) -> None:
    """Search supports filtering by city."""
    headers = _create_admin_headers(client, db_session)
    client.post(
        "/api/events",
        json=_event_payload(
            event_code="CITY-1",
            name="Mumbai Music Fest",
            city="Mumbai",
            category="Music",
        ),
        headers=headers,
    )
    client.post(
        "/api/events",
        json=_event_payload(
            event_code="CITY-2",
            name="Delhi Comedy Night",
            city="Delhi",
            category="Comedy",
        ),
        headers=headers,
    )

    by_city = client.get("/api/events/search", params={"city": "mumbai"})
    assert by_city.status_code == 200
    assert [e["event_code"] for e in by_city.json()["items"]] == ["CITY-1"]
