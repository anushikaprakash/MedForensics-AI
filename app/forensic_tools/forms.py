from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileRequired
from wtforms import BooleanField, SelectField, SubmitField
from wtforms.validators import DataRequired, InputRequired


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
