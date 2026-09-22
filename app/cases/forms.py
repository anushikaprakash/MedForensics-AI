"""Server-validated forms for case-management operations."""

from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length

from app.models import CASE_PRIORITIES, CASE_STATUSES, INCIDENT_TYPES


class CaseForm(FlaskForm):
    title = StringField(
        "Case title",
        validators=[DataRequired(message="Case title is required."), Length(max=150)],
        filters=[lambda value: value.strip() if value else value],
    )
    hospital_name = StringField(
        "Hospital name",
        validators=[DataRequired(message="Hospital name is required."), Length(max=150)],
        filters=[lambda value: value.strip() if value else value],
    )
    incident_type = SelectField(
        "Incident type",
        choices=[(value, value) for value in INCIDENT_TYPES],
        validators=[DataRequired(message="Select a valid incident type.")],
    )
    description = TextAreaField(
        "Description",
        validators=[Length(max=4000)],
        filters=[lambda value: value.strip() if value else value],
    )
    status = SelectField(
        "Status",
        choices=[(value, value) for value in CASE_STATUSES],
        validators=[DataRequired(message="Select a valid status.")],
    )
    priority = SelectField(
        "Priority",
        choices=[(value, value) for value in CASE_PRIORITIES],
        validators=[DataRequired(message="Select a valid priority.")],
    )
    investigator_name = StringField(
        "Investigator name",
        validators=[Length(max=120)],
        filters=[lambda value: value.strip() if value else value],
    )
    submit = SubmitField("Save case")


class StatusForm(FlaskForm):
    status = SelectField(
        "Case status",
        choices=[(value, value) for value in CASE_STATUSES],
        validators=[DataRequired(message="Select a valid status.")],
    )
    submit = SubmitField("Update status")


class DeleteForm(FlaskForm):
    submit = SubmitField("Delete case")
