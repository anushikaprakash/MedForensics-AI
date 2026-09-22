"""Reusable authentication account-state services."""

from app.extensions import db
from app.models import User


def unlock_user(user: User) -> None:
    """Clear an account-level login lock without changing its password."""
    user.failed_login_attempts = 0
    user.locked_until = None
    db.session.commit()
