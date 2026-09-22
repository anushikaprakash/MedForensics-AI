"""Case-management services and validation helpers."""

from datetime import datetime, timezone

from sqlalchemy import text

from app.extensions import db
from app.models import Case


def generate_case_number(now: datetime | None = None) -> str:
    """Atomically reserve and return the next yearly case number.

    SQLite's upsert executes as one write statement. The sequence record survives
    case deletion, so previously issued numbers are never derived from row counts
    or reused within the same database.
    """
    year = (now or datetime.now(timezone.utc)).year
    statement = text(
        """
        INSERT INTO case_number_sequences (year, last_number)
        VALUES (:year, 1)
        ON CONFLICT(year)
        DO UPDATE SET last_number = last_number + 1
        RETURNING last_number
        """
    )
    next_number = db.session.execute(statement, {"year": year}).scalar_one()
    return f"MF-{year}-{next_number:04d}"


def create_case(**case_data) -> Case:
    """Create and stage a case with a reserved case number."""
    case = Case(case_number=generate_case_number(), **case_data)
    db.session.add(case)
    return case


def normalized_optional(value: str | None) -> str | None:
    """Return stripped optional text or ``None`` when empty."""
    if value is None:
        return None
    normalized = value.strip()
    return normalized or None
