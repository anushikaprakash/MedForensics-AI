"""CSRF-protected Phase 16 workflow forms."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, URL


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


class ConnectedInvestigationForm(FlaskForm):
    investigation_title = StringField(
        "Investigation title", validators=[DataRequired(), Length(min=5, max=150)]
    )
    application_name = StringField(
        "Application name", validators=[DataRequired(), Length(min=2, max=150)]
    )
    application_url = StringField(
        "Application URL", validators=[DataRequired(), Length(max=500), URL(require_tld=False)]
    )
    connection_type = SelectField(
        "Connection type",
        choices=(
            ("CONNECTED_APPLICATION", "Authorized local application — connected evidence"),
            ("URL_ONLY_LIMITED", "External target — evidence upload required"),
        ),
        default="CONNECTED_APPLICATION",
        validators=[DataRequired()],
    )
    authorization_confirmed = BooleanField(
        "I confirm that I am authorized to investigate this application.",
        validators=[DataRequired(message="Authorization confirmation is required.")],
    )
    submit = SubmitField("Start Investigation")


class ConnectedReviewForm(FlaskForm):
    human_review_state = SelectField(
        "Human review",
        choices=(
            ("SUPPORTED", "Supported"),
            ("NOT_SUPPORTED", "Not supported"),
            ("INCONCLUSIVE", "Inconclusive"),
        ),
        validators=[DataRequired()],
    )
    human_review_note = TextAreaField(
        "Investigator review note", validators=[Length(max=4000)]
    )
    submit = SubmitField("Save Human Review")
