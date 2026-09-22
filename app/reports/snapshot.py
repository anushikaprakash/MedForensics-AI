import hashlib
import json

from .context_builder import build_context


def config_dict(configuration):
    return {
        key: getattr(configuration, key)
        for key in (
            "report_title",
            "report_type",
            "purpose",
            "prepared_for",
            "prepared_by",
            "organization_name",
        )
    } | {
        key: getattr(configuration, key)
        for key in dir(configuration)
        if key.startswith("include_")
    }


def snapshot_hash(context, configuration):
    payload = {"context": context, "configuration": config_dict(configuration)}
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def snapshot_context(case, configuration):
    """Rebuild the same source context used when a report was generated."""

    context = build_context(case, configuration)
    if configuration.include_mfai_assistance:
        from app.mfai.services import analyze_case_for_report

        context["mfai"] = analyze_case_for_report(case)
    else:
        context["mfai"] = []
    return context


def is_stale(run):
    current = snapshot_context(run.case, run.configuration)
    return snapshot_hash(current, run.configuration) != run.source_snapshot_hash
