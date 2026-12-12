import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserRegisterRequest(BaseModel):
    """Public registration payload (role cannot be chosen by the caller)."""

    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def validate_non_blank_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name cannot be blank")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_non_blank_password(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Password cannot be blank")
        return value


class UserLoginRequest(BaseModel):
    """User login credentials payload."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    """Public user representation omitting sensitive credentials."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
    role: str
    created_at: datetime


class TokenResponse(BaseModel):
    """Bearer JWT response returned after successful authentication."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"


class AdminStatusResponse(BaseModel):
    """Response for the admin-protected verification route."""

    status: Literal["ok"] = "ok"
    admin_email: str
