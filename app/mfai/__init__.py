"""Application-facing MFAI-Core integration helpers.

This package is deliberately not a Flask blueprint and owns no database model.
It exposes the frozen Phase 14 adapter through existing, authorized workflows.
"""

from .services import analyze_event, analyze_case_for_report, is_enabled

__all__ = ["analyze_event", "analyze_case_for_report", "is_enabled"]
