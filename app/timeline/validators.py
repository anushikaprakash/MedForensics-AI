from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, SubmitField
from wtforms.validators import Length, Optional

from app.models import TIMELINE_IMPORTANCE


class TimelineActionForm(FlaskForm):
    submit = SubmitField("Build Timeline")


class ImportanceForm(FlaskForm):
    importance = SelectField("Investigator Importance", choices=[(v, v) for v in TIMELINE_IMPORTANCE])
    submit = SubmitField("Update Importance")


class NoteForm(FlaskForm):
    note = StringField("Investigator Note", validators=[Optional(), Length(max=2000)])
    submit = SubmitField("Save Note")
