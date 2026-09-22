"""Administrative account and assignment forms."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, Optional

from app.models import CASE_ACCESS_LEVELS, USER_ROLES


class UserCreateForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=80)])
    display_name = StringField("Display name", validators=[DataRequired(), Length(max=120)])
    email = StringField("Email", validators=[Optional(), Length(max=254)])
    role = SelectField("Role", choices=[(item, item) for item in USER_ROLES], validators=[DataRequired()])
    password = PasswordField("Temporary password", validators=[DataRequired(), Length(min=12, max=128)])
    must_change_password = BooleanField("Require password change at next sign-in", default=True)
    submit = SubmitField("Create user")


class UserEditForm(FlaskForm):
    display_name = StringField("Display name", validators=[DataRequired(), Length(max=120)])
    email = StringField("Email", validators=[Optional(), Length(max=254)])
    role = SelectField("Role", choices=[(item, item) for item in USER_ROLES], validators=[DataRequired()])
    is_active = BooleanField("Active account")
    submit = SubmitField("Save changes")


class PasswordResetForm(FlaskForm):
    new_password = PasswordField("New temporary password", validators=[DataRequired(), Length(min=12, max=128)])
    submit = SubmitField("Reset password")


class AssignmentForm(FlaskForm):
    user_id = SelectField("User", coerce=int, validators=[DataRequired()])
    access_level = SelectField(
        "Access level", choices=[(item, item) for item in CASE_ACCESS_LEVELS], validators=[DataRequired()]
    )
    submit = SubmitField("Save assignment")


class ActionForm(FlaskForm):
    submit = SubmitField("Confirm")
