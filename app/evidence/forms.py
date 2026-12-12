"""CSRF-protected forms for evidence upload and metadata workflows."""

from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileRequired
from wtforms import DateTimeLocalField, RadioField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional

from app.models import EVIDENCE_TYPES


def strip_optional(value):
    return value.strip() if value else value


class EvidenceUploadForm(FlaskForm):
    evidence_file = FileField(
        "Evidence file",
        validators=[FileRequired(message="Select an evidence file to upload.")],
    )
    evidence_type = SelectField(
        "Evidence type",
        choices=[(value, value) for value in EVIDENCE_TYPES],
        validators=[DataRequired(message="Select a valid evidence type.")],
    )
    source_system = StringField(
        "Source system",
        validators=[Length(max=150)],
        filters=[strip_optional],
    )
    description = TextAreaField(
        "Description",
        validators=[Length(max=4000)],
        filters=[strip_optional],
    )
    uploaded_by = StringField(
        "Uploaded by",
        validators=[Length(max=120)],
        filters=[strip_optional],
    )
    notes = TextAreaField(
        "Notes",
        validators=[Length(max=4000)],
        filters=[strip_optional],
    )
    collection_method = StringField(
        "Collection method", validators=[Length(max=160)], filters=[strip_optional]
    )
    collected_at = DateTimeLocalField(
        "Collection timestamp", format="%Y-%m-%dT%H:%M", validators=[Optional()]
    )
    acquisition_information = TextAreaField(
        "Acquisition information", validators=[Length(max=4000)], filters=[strip_optional]
    )
    provenance = TextAreaField(
        "Provenance", validators=[Length(max=4000)], filters=[strip_optional]
    )
    submit = SubmitField("Upload evidence")


class EvidenceMetadataForm(FlaskForm):
    evidence_type = SelectField(
        "Evidence type",
        choices=[(value, value) for value in EVIDENCE_TYPES],
        validators=[DataRequired(message="Select a valid evidence type.")],
    )
    source_system = StringField(
        "Source system", validators=[Length(max=150)], filters=[strip_optional]
    )
    description = TextAreaField(
        "Description", validators=[Length(max=4000)], filters=[strip_optional]
    )
    uploaded_by = StringField(
        "Uploaded by", validators=[Length(max=120)], filters=[strip_optional]
    )
    notes = TextAreaField(
        "Notes", validators=[Length(max=4000)], filters=[strip_optional]
    )
    collection_method = StringField(
        "Collection method", validators=[Length(max=160)], filters=[strip_optional]
    )
    collected_at = DateTimeLocalField(
        "Collection timestamp", format="%Y-%m-%dT%H:%M", validators=[Optional()]
    )
    acquisition_information = TextAreaField(
        "Acquisition information", validators=[Length(max=4000)], filters=[strip_optional]
    )
    provenance = TextAreaField(
        "Provenance", validators=[Length(max=4000)], filters=[strip_optional]
    )
    submit = SubmitField("Save metadata")


class EvidenceActionForm(FlaskForm):
    submit = SubmitField("Confirm")


class MeridianPackageImportForm(FlaskForm):
    package_file = FileField(
        "Meridian evidence package",
        validators=[FileRequired(message="Select a Meridian ZIP package to import.")],
    )
    destination = RadioField(
        "Destination",
        choices=(("existing", "Attach to Existing Investigation"),
                 ("new", "Create New Investigation")),
        validators=[DataRequired(message="Select an import destination.")],
        default="existing",
    )
    case_id = SelectField("Existing investigation", choices=[], coerce=int, validate_choice=False)
    submit = SubmitField("Validate and import package")
