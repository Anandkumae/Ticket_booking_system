from datetime import timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_access_token
from app.models import User, UserRole


def _register_payload(
    *,
    name: str = "Alice User",
    email: str = "alice@example.com",
    password: str = "StrongPass123!",
) -> dict[str, str]:
    return {"name": name, "email": email, "password": password}


def test_register_user_success(client: TestClient, db_session: Session) -> None:
    """POST /api/auth/register creates a normal user with Argon2 hash and safe response."""
    response = client.post("/api/auth/register", json=_register_payload())

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Alice User"
    assert data["email"] == "alice@example.com"
    assert data["role"] == UserRole.USER.value
    assert "id" in data
    assert "created_at" in data
    assert "password" not in data
    assert "password_hash" not in data

    user = db_session.scalar(select(User).where(User.email == "alice@example.com"))
    assert user is not None
    assert user.password_hash != "StrongPass123!"
    assert user.password_hash.startswith("$argon2")


def test_register_cannot_self_assign_admin_role(
    client: TestClient, db_session: Session
) -> None:
    """Public registration ignores/blocks user-supplied admin role escalation."""
    payload = {**_register_payload(email="sneaky@example.com"), "role": "admin"}
    response = client.post("/api/auth/register", json=payload)

    assert response.status_code in (201, 422)
    if response.status_code == 201:
        assert response.json()["role"] == UserRole.USER.value
        user = db_session.scalar(select(User).where(User.email == "sneaky@example.com"))
        assert user is not None
        assert user.role == UserRole.USER.value


def test_register_duplicate_email_rejected(client: TestClient) -> None:
    """Duplicate email registration (case-insensitive) returns 409 Conflict."""
    first = client.post("/api/auth/register", json=_register_payload(email="dup@example.com"))
    assert first.status_code == 201

    second = client.post("/api/auth/register", json=_register_payload(email="DUP@example.com"))
    assert second.status_code == 409


@pytest.mark.parametrize("bad_email", ["not-an-email", "missing-domain@", "@missing-local.com", ""])
def test_register_invalid_email_rejected(client: TestClient, bad_email: str) -> None:
    """Malformed email addresses are rejected with 422."""
    response = client.post(
        "/api/auth/register",
        json=_register_payload(email=bad_email),
    )
    assert response.status_code == 422


@pytest.mark.parametrize("bad_password", ["", "short", "1234567", "        "])
def test_register_invalid_password_rejected(client: TestClient, bad_password: str) -> None:
    """Short or blank passwords are rejected with 422."""
    response = client.post(
        "/api/auth/register",
        json=_register_payload(email="pw@example.com", password=bad_password),
    )
    assert response.status_code == 422


def test_login_success(client: TestClient) -> None:
    """POST /api/auth/login verifies credentials and returns a usable Bearer JWT."""
    reg = client.post("/api/auth/register", json=_register_payload(email="login@example.com"))
    assert reg.status_code == 201

    login_resp = client.post(
        "/api/auth/login",
        json={"email": "login@example.com", "password": "StrongPass123!"},
    )
    assert login_resp.status_code == 200
    token_data = login_resp.json()
    assert token_data["token_type"] == "bearer"
    assert isinstance(token_data["access_token"], str)
    assert len(token_data["access_token"]) > 20

    me_resp = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "login@example.com"
    assert "password_hash" not in me_resp.json()


def test_login_incorrect_password_rejected(client: TestClient) -> None:
    """Wrong password (or unknown email) returns 401 Unauthorized."""
    client.post("/api/auth/register", json=_register_payload(email="wrongpw@example.com"))

    bad_pw = client.post(
        "/api/auth/login",
        json={"email": "wrongpw@example.com", "password": "WrongPassword!"},
    )
    assert bad_pw.status_code == 401

    unknown_email = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "StrongPass123!"},
    )
    assert unknown_email.status_code == 401


def test_missing_token_rejected(client: TestClient) -> None:
    """Protected routes reject requests without an Authorization Bearer token."""
    me_resp = client.get("/api/auth/me")
    assert me_resp.status_code == 401

    admin_resp = client.get("/api/admin/status")
    assert admin_resp.status_code == 401


def test_expired_token_rejected(client: TestClient) -> None:
    """Protected routes reject expired JWTs with 401 Unauthorized."""
    reg = client.post("/api/auth/register", json=_register_payload(email="expired@example.com"))
    user_id = reg.json()["id"]

    expired_token = create_access_token(
        subject=user_id,
        extra_claims={"role": UserRole.USER.value},
        expires_delta=timedelta(minutes=-5),
    )
    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401


def test_invalid_token_signature_rejected(client: TestClient) -> None:
    """Protected routes reject JWTs signed with the wrong secret."""
    reg = client.post("/api/auth/register", json=_register_payload(email="forged@example.com"))
    user_id = reg.json()["id"]
    settings = get_settings()

    forged_token = jwt.encode(
        {"sub": user_id, "role": UserRole.ADMIN.value},
        "completely-wrong-secret-key",
        algorithm=settings.algorithm,
    )
    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {forged_token}"},
    )
    assert response.status_code == 401


def test_normal_user_accessing_admin_endpoint_forbidden(client: TestClient) -> None:
    """Authenticated normal user receives 403 Forbidden on admin-only endpoint."""
    client.post("/api/auth/register", json=_register_payload(email="normal@example.com"))
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "normal@example.com", "password": "StrongPass123!"},
    )
    token = login_resp.json()["access_token"]

    admin_resp = client.get(
        "/api/admin/status",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert admin_resp.status_code == 403


def test_admin_accessing_admin_endpoint_allowed(
    client: TestClient, db_session: Session
) -> None:
    """Admin created via controlled bootstrap can authenticate and access admin routes."""
    from app.services.auth_service import bootstrap_admin

    admin_user = bootstrap_admin(
        db=db_session,
        name="Platform Admin",
        email="admin@example.com",
        password="AdminStrongPass123!",
    )
    assert admin_user.role == UserRole.ADMIN.value

    login_resp = client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "AdminStrongPass123!"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    admin_resp = client.get(
        "/api/admin/status",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert admin_resp.status_code == 200
    assert admin_resp.json()["status"] == "ok"
    assert admin_resp.json()["admin_email"] == "admin@example.com"
