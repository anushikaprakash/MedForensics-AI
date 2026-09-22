"""CSRF-protected Phase 16 workflow forms."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, SubmitField
from wtforms.validators import DataRequired


class ActionForm(FlaskForm):
    submit = SubmitField("Confirm")


class ArchiveForm(FlaskForm):
    acknowledge = BooleanField(
        "I understand that archive preserves the case and makes it read-only.",
        validators=[DataRequired()],
    )
    submit = SubmitField("Archive Case")


class PackageForm(FlaskForm):
    case_summary = BooleanField("Case summary", default=True)
    evidence_manifest = BooleanField("Evidence manifest", default=True)
    timeline = BooleanField("Timeline CSV", default=True)
    findings = BooleanField("Findings CSV", default=True)
    claims = BooleanField("Claims CSV", default=True)
    report_pdf = BooleanField("Latest report PDF", default=True)
    report_json = BooleanField("Latest report JSON", default=True)
    audit_summary = BooleanField("Audit summary CSV", default=True)
    lineage = BooleanField("Evidence lineage JSON", default=True)
    submit = SubmitField("Create Investigation Package")

    def selected(self) -> tuple[str, ...]:
        return tuple(
            name for name in (
                "case_summary", "evidence_manifest", "timeline", "findings",
                "claims", "report_pdf", "report_json", "audit_summary", "lineage",
            ) if getattr(self, name).data
        )
