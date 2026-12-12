from flask_wtf import FlaskForm
from wtforms import BooleanField,SelectField,StringField,SubmitField,TextAreaField
from wtforms.validators import DataRequired,Length
from .constants import REPORT_TYPES,SECTIONS
class ReportForm(FlaskForm):
 report_title=StringField("Report title",validators=[DataRequired(),Length(min=5,max=200)]);report_type=SelectField("Report type",choices=[(x,x) for x in REPORT_TYPES]);purpose=TextAreaField("Purpose",validators=[Length(max=1000)]);prepared_for=StringField("Prepared for",validators=[Length(max=200)]);prepared_by=StringField("Prepared by",validators=[Length(max=200)]);organization_name=StringField("Organization",validators=[Length(max=200)])
 include_executive_summary=BooleanField("Executive Summary",default=True)
 include_case_information=BooleanField("Case Information",default=True)
 include_evidence_inventory=BooleanField("Evidence Inventory",default=True)
 include_chain_of_custody=BooleanField("Chain of Custody",default=True)
 include_event_summary=BooleanField("Event Summary",default=True)
 include_timeline=BooleanField("Timeline",default=True)
 include_findings=BooleanField("Findings",default=True)
 include_claim_verification=BooleanField("Claim Verification",default=True)
 include_investigator_notes=BooleanField("Investigator Notes",default=True)
 include_ai_assistance=BooleanField("AI Assistance",default=False)
 include_mfai_assistance=BooleanField("MFAI-Core Event Analysis — Not a Verified Finding",default=False)
 include_evidence_gaps=BooleanField("Evidence Gaps",default=True)
 include_recommendations=BooleanField("Recommendations",default=True)
 include_appendices=BooleanField("Appendices",default=True)
 submit=SubmitField("Generate PDF Report")
class ActionForm(FlaskForm):submit=SubmitField("Submit")
def selected(form):return [k for k,_ in SECTIONS if getattr(form,f"include_{k}").data]
