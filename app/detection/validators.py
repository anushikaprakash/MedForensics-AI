from flask_wtf import FlaskForm
from wtforms import SelectField,StringField,SubmitField
from wtforms.validators import Length,Optional
from app.models import FINDING_STATUSES
class ActionForm(FlaskForm): submit=SubmitField("Confirm")
class StatusForm(FlaskForm):
    status=SelectField("Decision",choices=[(x,x) for x in FINDING_STATUSES]); reviewed_by=StringField("Reviewed by",validators=[Optional(),Length(max=120)]); submit=SubmitField("Update Decision")
class NoteForm(FlaskForm): note=StringField("Investigator Note",validators=[Optional(),Length(max=3000)]); submit=SubmitField("Save Note")
class ConclusionForm(FlaskForm): conclusion=StringField("Investigator Conclusion",validators=[Optional(),Length(max=5000)]); submit=SubmitField("Save Conclusion")
