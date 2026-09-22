"""Trailing, same-case and same-evidence normalized-event context selection."""

from __future__ import annotations

from datetime import timedelta

from .adapter import normalized_utc_datetime
from .validators import IntegrationContextError


class MedForensicsContextBuilder:
    """Select only past events in the current logical evidence scope."""

    def __init__(self, session=None, *, max_context_minutes: int = 15):
        self.session = session
        self.max_context_minutes = max_context_minutes

    def build(self, current_event) -> list:
        if self.session is None:
            return []
        case_id = getattr(current_event, "case_id", None)
        evidence_id = getattr(current_event, "evidence_id", None)
        current_id = getattr(current_event, "id", None)
        if case_id is None or evidence_id is None:
            raise IntegrationContextError("event case and evidence scope are required")
        current_time = normalized_utc_datetime(current_event)
        lower = current_time - timedelta(minutes=self.max_context_minutes)
        model = type(current_event)
        try:
            candidates = (
                self.session.query(model)
                .filter(model.case_id == case_id, model.evidence_id == evidence_id)
                .all()
            )
        except Exception as exc:
            raise IntegrationContextError("normalized-event context query failed") from exc
        selected = []
        for candidate in candidates:
            if current_id is not None and getattr(candidate, "id", None) == current_id:
                continue
            candidate_time = normalized_utc_datetime(candidate)
            if lower <= candidate_time <= current_time:
                selected.append((candidate_time, str(getattr(candidate, "event_number", "")), candidate))
        selected.sort(key=lambda item: (item[0], item[1]))
        return [item[2] for item in selected]
