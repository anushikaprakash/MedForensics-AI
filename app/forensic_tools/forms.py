from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileRequired
from wtforms import BooleanField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, InputRequired, Length


class ToolRunForm(FlaskForm):
    evidence_id = SelectField("Preserved evidence", coerce=int, validators=[DataRequired()], validate_choice=False)
    tool_id = SelectField("Forensic tool", choices=(
        ("autopsy", "Autopsy desktop bridge"), ("volatility3", "Volatility 3"),
        ("tshark", "TShark"), ("wireshark", "Wireshark desktop companion"),
        ("yara", "YARA"), ("exiftool", "ExifTool"),
    ), validators=[DataRequired()])
    volatility_plugin = SelectField("Volatility plugin", choices=(
        ("windows.info", "Windows: system information"), ("windows.pslist", "Windows: process list"),
        ("windows.netscan", "Windows: network scan"), ("linux.pslist", "Linux: process list"),
        ("linux.bash", "Linux: bash history"), ("mac.pslist", "macOS: process list"),
    ))
    submit = SubmitField("Start verified tool workflow")


class AutopsyImportForm(FlaskForm):
    result_file = FileField("Real Autopsy export", validators=[FileRequired()])
    analysis_attested = BooleanField(
        "I performed this analysis in the installed Autopsy application and selected its genuine export.",
        validators=[InputRequired(message="Confirm that this is a genuine Autopsy export.")],
    )
    submit = SubmitField("Import and link result")


class ActionForm(FlaskForm):
    submit = SubmitField("Confirm")


class ForensicAcquisitionForm(FlaskForm):
    case_id = SelectField("Investigation", coerce=int, choices=[], validators=[DataRequired()], validate_choice=False)
    source_file = FileField("Authorized source file / existing image", validators=[FileRequired()])
    source_description = StringField("Source description", validators=[DataRequired(), Length(max=300)])
    source_type = SelectField("Source type", choices=(
        ("AUTHORIZED_SOURCE_FILE", "Authorized source file / existing image"),
        ("LOGICAL_EVIDENCE", "Logical evidence acquisition"),
    ), validators=[DataRequired()])
    evidence_type = SelectField("Resulting evidence type", choices=(
        ("Disk / Logical Forensic Image", "Disk / logical forensic image"),
        ("Memory Evidence", "Memory image (only for a genuine supplied memory dump)"),
        ("General File Evidence", "General logical file acquisition"),
    ), validators=[DataRequired()])
    image_format = SelectField("Image format", choices=(("RAW/DD", "RAW / DD (byte-for-byte)"),), validators=[DataRequired()])
    notes = TextAreaField("Optional notes", validators=[Length(max=4000)])
    authorization_confirmed = BooleanField(
        "I confirm that I am authorized to acquire this evidence.",
        validators=[InputRequired(message="Authorization confirmation is required.")],
    )
    submit = SubmitField("Create Forensic Image")
