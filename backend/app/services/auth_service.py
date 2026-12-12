import logging

from pydantic import EmailStr, TypeAdapter
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models import User, UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.auth import UserLoginRequest, UserRegisterRequest

logger = logging.getLogger("app.auth")


class DuplicateEmailError(Exception):
    """Raised when attempting to register with an already-registered email."""


class InvalidCredentialsError(Exception):
    """Raised when login email or password verification fails."""


def normalize_email(email: str) -> str:
    """Canonicalize email addresses for case-insensitive uniqueness."""
    return email.strip().lower()


class AuthService:
    """Business logic for user registration and JWT authentication."""

    def __init__(self, user_repository: UserRepository) -> None:
        self.user_repository = user_repository

    def register_user(self, payload: UserRegisterRequest) -> User:
        """Register a new standard user with Argon2 password hashing."""
        email = normalize_email(str(payload.email))
        if self.user_repository.get_by_email(email) is not None:
            raise DuplicateEmailError("An account with this email already exists")

        password_hash = hash_password(payload.password)
        try:
            # Public registration always assigns the standard user role.
            return self.user_repository.create_user(
                name=payload.name,
                email=email,
                password_hash=password_hash,
                role=UserRole.USER,
            )
        except IntegrityError as exc:
            self.user_repository.db.rollback()
            raise DuplicateEmailError("An account with this email already exists") from exc

    def authenticate_user(self, payload: UserLoginRequest) -> str:
        """Validate email and password and return a signed JWT access token."""
        email = normalize_email(str(payload.email))
        user = self.user_repository.get_by_email(email)
        if user is None or not verify_password(payload.password, user.password_hash):
            logger.warning("Failed login attempt for email=%s", email)
            raise InvalidCredentialsError("Invalid email or password")

        return create_access_token(
            subject=str(user.id),
            extra_claims={"role": user.role},
        )


def bootstrap_admin(
    *,
    db: Session,
    name: str,
    email: str,
    password: str,
) -> User:
    """Create an admin account through a controlled server-side process."""
    cleaned_name = name.strip()
    if not cleaned_name:
        raise ValueError("Admin name cannot be blank")
    if len(password) < 8 or not password.strip():
        raise ValueError("Admin password must be at least 8 non-whitespace characters")

    normalized_email = normalize_email(email)
    TypeAdapter(EmailStr).validate_python(normalized_email)
    repo = UserRepository(db)
    existing = repo.get_by_email(normalized_email)
    if existing is not None:
        if existing.role != UserRole.ADMIN.value:
            raise ValueError(
                f"User '{normalized_email}' already exists with non-admin role '{existing.role}'"
            )
        return existing

    return repo.create_user(
        name=cleaned_name,
        email=normalized_email,
        password_hash=hash_password(password),
        role=UserRole.ADMIN,
    )
