from flask_wtf import FlaskForm
from wtforms import SelectField, SubmitField, TextAreaField
from wtforms.validators import Length


class MFAIAnalysisForm(FlaskForm):
    submit = SubmitField("Run MFAI-Core analysis")


class MFAIReviewForm(FlaskForm):
    review_state = SelectField("Investigator review", choices=(
        ("SUPPORTED", "Supported"), ("NOT_SUPPORTED", "Not supported"),
        ("INCONCLUSIVE", "Inconclusive"), ("UNREVIEWED", "Reset to unreviewed"),
    ))
    review_note = TextAreaField("Review note", validators=[Length(max=2000)])
    submit = SubmitField("Save review")


class MFAIBatchForm(FlaskForm):
    submit = SubmitField("Analyze Eligible Case Events")
