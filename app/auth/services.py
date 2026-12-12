"""Reusable authentication account-state services."""

import re

from app.extensions import db
from app.models import User


class ProfileUpdateError(ValueError):
    pass


def update_profile(user: User, display_name: str, email_value: str) -> tuple[str, ...]:
    name = " ".join((display_name or "").split())
    if not name:
        raise ProfileUpdateError("Full name is required.")
    email = (email_value or "").strip().lower() or None
    if email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise ProfileUpdateError("Enter a valid email address.")
    duplicate = db.session.scalar(
        db.select(User.id).where(User.email == email, User.id != user.id)
    ) if email else None
    if duplicate:
        raise ProfileUpdateError("That email address is already in use.")
    changed = []
    if user.display_name != name:
        user.display_name = name
        changed.append("display_name")
    if user.email != email:
        user.email = email
        changed.append("email")
    db.session.commit()
    return tuple(changed)


def unlock_user(user: User) -> None:
    """Clear an account-level login lock without changing its password."""
    user.failed_login_attempts = 0
    user.locked_until = None
    db.session.commit()
