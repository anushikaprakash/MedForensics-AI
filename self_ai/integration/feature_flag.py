"""Fail-closed resolution of the independent MFAI feature flag."""

from __future__ import annotations


_TRUE = frozenset({"1", "true", "yes", "on"})
_FALSE = frozenset({"0", "false", "no", "off", ""})


def resolve_mfai_enabled(value=None) -> bool:
    """Return true only for an explicit supported enable value; default is false."""
    if value is True:
        return True
    if value is False or value is None:
        return False
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in _TRUE:
            return True
        if normalized in _FALSE:
            return False
    return False
