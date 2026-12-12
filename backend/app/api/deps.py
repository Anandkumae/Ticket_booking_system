import uuid
from collections.abc import Callable, Generator
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db_session
from app.core.security import decode_access_token
from app.models import User, UserRole
from app.repositories.booking_repository import BookingRepository
from app.repositories.event_repository import EventRepository
from app.repositories.health_repository import HealthRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.services.booking_service import BookingService
from app.services.checkout_service import CheckoutService
from app.services.event_service import EventService
from app.services.health_service import HealthService
from app.services.ticket_service import TicketService

bearer_scheme = HTTPBearer(auto_error=False)


def get_db() -> Generator[Session, None, None]:
    """Provide a request-scoped database session."""
    yield from get_db_session()


DbSessionDep = Annotated[Session, Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_health_service(db: DbSessionDep, settings: SettingsDep) -> HealthService:
    """Build HealthService with its repository and configuration dependencies."""
    repository = HealthRepository(db)
    return HealthService(repository=repository, settings=settings)


def get_auth_service(db: DbSessionDep) -> AuthService:
    """Build AuthService with its UserRepository dependency."""
    return AuthService(user_repository=UserRepository(db))


def get_event_service(db: DbSessionDep) -> EventService:
    """Build EventService with its EventRepository dependency."""
    return EventService(event_repository=EventRepository(db))


def get_booking_service(db: DbSessionDep) -> BookingService:
    """Build BookingService with its BookingRepository dependency."""
    return BookingService(booking_repository=BookingRepository(db))


def get_checkout_service(db: DbSessionDep) -> CheckoutService:
    """Build CheckoutService with its dependencies."""
    booking_repository = BookingRepository(db)
    ticket_service = TicketService(booking_repository=booking_repository)
    return CheckoutService(
        booking_repository=booking_repository,
        ticket_service=ticket_service,
    )


def get_ticket_service(db: DbSessionDep) -> TicketService:
    """Build TicketService with its dependencies."""
    booking_repository = BookingRepository(db)
    return TicketService(booking_repository=booking_repository)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DbSessionDep,
) -> User:
    """Validate the Bearer JWT and load the authenticated User from PostgreSQL."""
    auth_headers = {"WWW-Authenticate": "Bearer"}
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers=auth_headers,
        )

    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers=auth_headers,
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers=auth_headers,
        ) from exc

    subject = payload.get("sub")
    if not isinstance(subject, str):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
            headers=auth_headers,
        )

    try:
        user_id = uuid.UUID(subject)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
            headers=auth_headers,
        ) from exc

    user = UserRepository(db).get_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user no longer exists",
            headers=auth_headers,
        )
    return user


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    """Create a FastAPI dependency enforcing role-based access control."""
    allowed_values = {role.value for role in allowed_roles}

    def _role_checker(
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if current_user.role not in allowed_values:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return current_user

    return _role_checker


HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]
AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
EventServiceDep = Annotated[EventService, Depends(get_event_service)]
BookingServiceDep = Annotated[BookingService, Depends(get_booking_service)]
CheckoutServiceDep = Annotated[CheckoutService, Depends(get_checkout_service)]
TicketServiceDep = Annotated[TicketService, Depends(get_ticket_service)]
CurrentUserDep = Annotated[User, Depends(get_current_user)]
AdminUserDep = Annotated[User, Depends(require_roles(UserRole.ADMIN))]
