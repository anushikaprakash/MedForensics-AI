"""Credential validation shared by forms, admin workflows, and CLI commands."""

import re


COMMON_PASSWORDS = {
    "password", "password123", "password123!", "123456789012", "qwerty123456",
    "adminadmin", "administrator", "letmein123456", "welcome12345", "medforensics",
}


def password_errors(password: str, *, username: str = "", email: str = "") -> list[str]:
    errors = []
    if len(password) < 12:
        errors.append("Password must contain at least 12 characters.")
    if len(password) > 128:
        errors.append("Password must contain no more than 128 characters.")
    lowered = password.casefold()
    if lowered in COMMON_PASSWORDS:
        errors.append("Choose a password that is not commonly used.")
    if username and username.casefold() in lowered:
        errors.append("Password must not contain the username.")
    email_local = email.split("@", 1)[0].casefold() if email else ""
    if email_local and len(email_local) >= 3 and email_local in lowered:
        errors.append("Password must not contain the email name.")
    classes = sum(bool(re.search(pattern, password)) for pattern in (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]"))
    word_count = len([word for word in re.split(r"[\s_-]+", password.strip()) if len(word) >= 3])
    if classes < 3 and word_count < 4:
        errors.append("Use at least three character types or a passphrase of four or more words.")
    return errors


def validate_password(password: str, *, username: str = "", email: str = "") -> None:
    errors = password_errors(password, username=username, email=email)
    if errors:
        raise ValueError(" ".join(errors))


def normalize_username(value: str) -> str:
    normalized = (value or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,79}", normalized):
        raise ValueError("Username must be 3-80 characters using letters, numbers, dot, dash, or underscore.")
    return normalized
