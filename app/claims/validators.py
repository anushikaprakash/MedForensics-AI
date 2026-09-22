import re
from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length
from .constants import CLAIM_STATUSES, CLAIM_TYPES, INVESTIGATOR_DECISIONS, REFERENCE_TYPES, RELATIONSHIPS

FORBIDDEN = ("api key", "system prompt", "ignore application rules", "ignore previous", "modify evidence", "declare guilt", "legally proven", "medically confirmed")

def normalize_text(value):
    return " ".join((value or "").split())

def validate_claim_text(value):
    text = normalize_text(value)
    if len(text) < 10: return False, "Claim text must contain at least 10 characters."
    if len(text) > 1000: return False, "Claim text cannot exceed 1000 characters."
    if re.search(r"<\s*/?\s*[a-z][^>]*>", text, re.I): return False, "Raw HTML is not permitted in claims."
    if any(ord(ch) < 32 and ch not in "\t\n\r" for ch in text): return False, "Control characters are not permitted."
    if any(term in text.lower() for term in FORBIDDEN): return False, "The claim contains an unsafe or out-of-scope instruction."
    return True, text

class ClaimForm(FlaskForm):
    claim_text = TextAreaField("Investigative claim", validators=[DataRequired(), Length(min=10, max=1000)])
    claim_type = SelectField("Claim type", choices=[(x,x) for x in CLAIM_TYPES])
    submitted_by = StringField("Submitted by", validators=[DataRequired(), Length(max=120)])
    claim_source = StringField("Claim source", validators=[Length(max=200)])
    status = SelectField("Status", choices=[(x,x) for x in CLAIM_STATUSES])
    submit = SubmitField("Save Claim")

class ActionForm(FlaskForm):
    submit = SubmitField("Submit")

class ManualLinkForm(FlaskForm):
    reference_type = SelectField("Record type", choices=[(x,x) for x in REFERENCE_TYPES])
    reference_id = StringField("Record ID", validators=[DataRequired(), Length(max=20)])
    relationship = SelectField("Relationship", choices=[(x,x) for x in RELATIONSHIPS])
    added_by = StringField("Added by", validators=[DataRequired(), Length(max=120)])

class ReviewForm(FlaskForm):
    investigator_decision = SelectField("Investigator decision", choices=[(x,x) for x in INVESTIGATOR_DECISIONS if x != "Not Reviewed"])
    reviewed_by = StringField("Reviewed by", validators=[DataRequired(), Length(max=120)])
    review_note = TextAreaField("Review note", validators=[Length(max=3000)])
    final_conclusion = TextAreaField("Final human conclusion", validators=[Length(max=5000)])
