"""CSRF-protected authentication forms."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, Optional


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(max=80)])
    password = PasswordField("Password", validators=[DataRequired(), Length(max=128)])
    submit = SubmitField("Sign in")


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField("Current password", validators=[DataRequired(), Length(max=128)])
    new_password = PasswordField("New password", validators=[DataRequired(), Length(min=12, max=128)])
    confirm_password = PasswordField("Confirm new password", validators=[DataRequired(), Length(max=128)])
    submit = SubmitField("Change password")


class LogoutForm(FlaskForm):
    submit = SubmitField("Sign out")


class ProfileSettingsForm(FlaskForm):
    display_name = StringField("Full Name", validators=[DataRequired(), Length(max=120)])
    email = StringField("Email Address", validators=[Optional(), Length(max=254)])
    submit = SubmitField("Save Profile")


class NotificationPreferencesForm(FlaskForm):
    notify_case_updates = BooleanField("Case Updates")
    notify_evidence_analysis = BooleanField("Evidence Analysis")
    notify_team_activity = BooleanField("Team Activity")
    notify_system_alerts = BooleanField("System Alerts")
    submit = SubmitField("Save notification preferences")
