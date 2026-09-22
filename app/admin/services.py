"""Administrative invariants for accounts and assignments."""

import re

from sqlalchemy import func

from app.auth.validators import normalize_username, validate_password
from app.extensions import db
from app.models import CaseAssignment, User, utc_now


class AdminServiceError(ValueError):
    pass


def _email(value: str) -> str | None:
    email = (value or "").strip().lower() or None
    if email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise AdminServiceError("Enter a valid email address.")
    return email


def active_admin_count() -> int:
    return db.session.scalar(
        db.select(func.count(User.id)).where(User.role == "Administrator", User.is_active.is_(True))
    ) or 0


def create_user(data: dict, actor: User) -> User:
    username = normalize_username(data["username"])
    email = _email(data.get("email") or "")
    validate_password(data["password"], username=username, email=email or "")
    if db.session.scalar(db.select(User).where(User.username == username)):
        raise AdminServiceError("That username is already in use.")
    if email and db.session.scalar(db.select(User).where(User.email == email)):
        raise AdminServiceError("That email address is already in use.")
    user = User(
        username=username,
        display_name=" ".join(data["display_name"].split()),
        email=email,
        role=data["role"],
        is_active=True,
        must_change_password=bool(data.get("must_change_password", True)),
        created_by_id=actor.id,
    )
    user.set_password(data["password"])
    db.session.add(user)
    db.session.commit()
    return user


def update_user(user: User, data: dict, actor: User) -> None:
    removing_last_admin = (
        user.role == "Administrator"
        and user.is_active
        and (data["role"] != "Administrator" or not data["is_active"])
        and active_admin_count() <= 1
    )
    if removing_last_admin:
        raise AdminServiceError("The final active administrator cannot be demoted or deactivated.")
    if user.id == actor.id and not data["is_active"]:
        raise AdminServiceError("You cannot deactivate your own signed-in account.")
    if user.is_active and not data["is_active"]:
        owned = db.session.scalars(
            db.select(CaseAssignment).where(
                CaseAssignment.user_id == user.id,
                CaseAssignment.access_level == "Owner",
                CaseAssignment.is_active.is_(True),
            )
        ).all()
        for assignment in owned:
            other_owner = db.session.scalar(
                db.select(CaseAssignment.id).join(User, User.id == CaseAssignment.user_id).where(
                    CaseAssignment.case_id == assignment.case_id,
                    CaseAssignment.access_level == "Owner",
                    CaseAssignment.is_active.is_(True),
                    CaseAssignment.id != assignment.id,
                    User.is_active.is_(True),
                )
            )
            if not other_owner:
                raise AdminServiceError("Reassign the user's sole-owned cases before deactivating the account.")
    email = _email(data.get("email") or "")
    existing = db.session.scalar(db.select(User).where(User.email == email, User.id != user.id)) if email else None
    if existing:
        raise AdminServiceError("That email address is already in use.")
    role_changed = user.role != data["role"]
    active_changed = user.is_active != data["is_active"]
    user.display_name = " ".join(data["display_name"].split())
    user.email = email
    user.role = data["role"]
    user.is_active = data["is_active"]
    if role_changed or active_changed:
        user.session_version += 1
    db.session.commit()


def reset_password(user: User, password: str, *, require_change: bool = True) -> None:
    """Set a validated password and restore a usable account-login state.

    Web-issued temporary passwords retain the secure default of requiring a
    change at next sign-in. The development-only recovery CLI may explicitly
    opt out so a professor demonstration can proceed without an extra account
    workflow.
    """
    validate_password(password, username=user.username, email=user.email or "")
    user.set_password(password)
    user.must_change_password = require_change
    user.failed_login_attempts = 0
    user.locked_until = None
    user.session_version += 1
    db.session.commit()


def save_assignment(case_id: int, user_id: int, level: str, actor_id: int) -> CaseAssignment:
    assignment = db.session.scalar(
        db.select(CaseAssignment).where(CaseAssignment.case_id == case_id, CaseAssignment.user_id == user_id)
    )
    if assignment is None:
        assignment = CaseAssignment(case_id=case_id, user_id=user_id, access_level=level)
        db.session.add(assignment)
    elif assignment.is_active and assignment.access_level == "Owner" and level != "Owner":
        other_owner = db.session.scalar(
            db.select(CaseAssignment.id).where(
                CaseAssignment.case_id == case_id,
                CaseAssignment.access_level == "Owner",
                CaseAssignment.is_active.is_(True),
                CaseAssignment.id != assignment.id,
            )
        )
        if not other_owner:
            raise AdminServiceError("The final active case owner cannot be changed to another access level.")
    assignment.access_level = level
    assignment.assigned_by_id = actor_id
    assignment.assigned_at = utc_now()
    assignment.is_active = True
    db.session.commit()
    return assignment


def remove_assignment(assignment: CaseAssignment) -> None:
    if assignment.access_level == "Owner" and assignment.is_active:
        other_owner = db.session.scalar(
            db.select(CaseAssignment.id).where(
                CaseAssignment.case_id == assignment.case_id,
                CaseAssignment.access_level == "Owner",
                CaseAssignment.is_active.is_(True),
                CaseAssignment.id != assignment.id,
            )
        )
        if not other_owner:
            raise AdminServiceError("The final active case owner cannot be removed.")
    assignment.is_active = False
    db.session.commit()
