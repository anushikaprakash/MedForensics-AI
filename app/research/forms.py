"""CSRF-protected experiment, replay, and timing forms."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, IntegerField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange, Optional

from .constants import AI_MODES, DATASET_SIZES, REPLAY_MODES, REPLAY_SPEEDS


class ExperimentForm(FlaskForm):
    name = StringField("Experiment name", validators=[DataRequired(), Length(min=3, max=160)])
    description = TextAreaField("Objective and description", validators=[Optional(), Length(max=4000)])
    scenario_code = SelectField("Scenario", validators=[DataRequired()])
    seed = IntegerField("Starting seed", validators=[DataRequired(), NumberRange(min=-(2**31), max=2**31-1)], default=42)
    run_count = IntegerField("Number of runs", validators=[DataRequired(), NumberRange(min=1, max=10)], default=1)
    dataset_size = SelectField("Dataset size", choices=[(value, value) for value in DATASET_SIZES], default="Base")
    ai_mode = SelectField("AI mode", choices=[(value, value) for value in AI_MODES], default="Fake Provider")
    replay_mode = SelectField("Replay mode", choices=[(value, value) for value in REPLAY_MODES], default="Instant")
    evaluate_report = BooleanField("Generate forensic pipeline report", default=True)
    evaluate_ai = BooleanField("Evaluate grounded AI", default=True)
    evaluate_timeline = BooleanField("Evaluate timeline", default=True)
    evaluate_detection = BooleanField("Evaluate detection", default=True)
    notes = TextAreaField("Research notes", validators=[Optional(), Length(max=4000)])
    submit = SubmitField("Create experiment")


class ActionForm(FlaskForm):
    submit = SubmitField("Run experiment")


class ReplayForm(FlaskForm):
    action = SelectField("Action", choices=[(value, value.title()) for value in ("start", "pause", "resume", "stop", "reset")], validators=[DataRequired()])
    speed = SelectField("Replay speed", choices=[(value, value) for value in REPLAY_SPEEDS], default="Instant")
    submit = SubmitField("Apply replay control")


class ManualTimingForm(FlaskForm):
    milliseconds = IntegerField("Manual workflow duration (milliseconds)", validators=[DataRequired(), NumberRange(min=1, max=86_400_000)])
    submit = SubmitField("Record measured manual time")

