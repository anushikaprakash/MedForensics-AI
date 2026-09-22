from .section_builders import build_sections
from .constants import DISCLAIMER
from app.version import APP_VERSION


def build_report(context,configuration,run_reference,version):
    return {
        "report": {
            "reference": run_reference,
            "version": version,
            "application_version": APP_VERSION,
            **context["metadata"],
            "disclaimer": DISCLAIMER,
        },
        "case": context["case"],
        "sections": build_sections(context,configuration),
        "references": [],
        "warnings": context["warnings"],
    }
