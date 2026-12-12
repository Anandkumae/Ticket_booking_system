import pytest

from app.core.config import normalize_database_url


@pytest.mark.parametrize(
    ("database_url", "expected"),
    [
        (
            "postgres://user:pass@db.example.com:5432/tickets",
            "postgresql+psycopg://user:pass@db.example.com:5432/tickets",
        ),
        (
            "postgresql://user:pass@db.example.com:5432/tickets",
            "postgresql+psycopg://user:pass@db.example.com:5432/tickets",
        ),
        (
            "postgresql+psycopg://user:pass@db.example.com:5432/tickets",
            "postgresql+psycopg://user:pass@db.example.com:5432/tickets",
        ),
        (
            "sqlite:///local.db",
            "sqlite:///local.db",
        ),
    ],
)
def test_normalize_database_url(database_url: str, expected: str) -> None:
    assert normalize_database_url(database_url) == expected
