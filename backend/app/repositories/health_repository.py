from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session


class HealthRepository:
    """Data-access helper for verifying database connectivity."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def ping(self) -> bool:
        """Execute a lightweight query to verify PostgreSQL connectivity."""
        try:
            self.db.execute(text("SELECT 1"))
            return True
        except SQLAlchemyError:
            return False
