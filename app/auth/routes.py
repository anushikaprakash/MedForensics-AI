"""Login, logout, account, and password-change routes."""

from datetime import timedelta
from urllib.parse import urlsplit

from flask import current_app, flash, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, limiter
from app.models import User, utc_now
from app.security.audit import record_event, request_ip

from . import auth
from .forms import ChangePasswordForm, LoginForm, LogoutForm, NotificationPreferencesForm, ProfileSettingsForm
from .services import ProfileUpdateError, update_profile
from .validators import validate_password


DUMMY_HASH = generate_password_hash("constant-dummy-credential-value", method="scrypt")


def safe_next_url(value: str | None) -> str | None:
    if not value or "\\" in value or value.startswith("//"):
        return None
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or not parsed.path.startswith("/"):
        return None
    return value


@auth.route("/auth/login", methods=["GET", "POST"])
@auth.route("/login", methods=["GET", "POST"])
@limiter.limit(lambda: current_app.config["LOGIN_RATE_LIMIT"], methods=["POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    form = LoginForm()
    if request.args.get("expired"):
        flash("Your session expired. Sign in again to continue.", "error")
    if form.validate_on_submit():
        username = form.username.data.strip().lower()
        user = db.session.scalar(db.select(User).where(User.username == username))
        valid_password = user.check_password(form.password.data) if user else check_password_hash(DUMMY_HASH, form.password.data)
        if not user or not valid_password or not user.is_active or user.is_locked:
            newly_locked = False
            if user and user.is_active and not user.is_locked:
                user.failed_login_attempts += 1
                if user.failed_login_attempts >= current_app.config["LOGIN_MAX_ATTEMPTS"]:
                    user.locked_until = utc_now() + timedelta(minutes=current_app.config["LOGIN_LOCKOUT_MINUTES"])
                    newly_locked = True
                db.session.commit()
            record_event(
                "Login failed", "Authentication", "Denied", user=user,
                details={"username": username, "reason": "invalid_credentials_or_account_state"},
            )
            if newly_locked:
                record_event("Account locked", "Authentication", "Denied", user=user)
            flash("Sign-in failed. Check your credentials or contact an administrator.", "error")
        else:
            user.failed_login_attempts = 0
            user.locked_until = None
            user.last_login_at = utc_now()
            user.last_login_ip = request_ip()
            db.session.commit()
            session.clear()
            login_user(user, remember=False, fresh=True)
            session["session_version"] = user.session_version
            session["last_activity"] = utc_now().timestamp()
            session.permanent = True
            record_event("Login succeeded", "Authentication", user=user)
            destination = safe_next_url(request.args.get("next") or request.form.get("next"))
            return redirect(destination or url_for("main.index"))
    return render_template("auth/login.html", form=form, next_url=safe_next_url(request.args.get("next")))


@auth.post("/auth/logout")
@auth.post("/logout")
def logout():
    form = LogoutForm()
    if not form.validate_on_submit():
        return render_template("errors/400.html"), 400
    record_event("Logout", "Authentication")
    logout_user()
    session.clear()
    flash("You have signed out safely.", "success")
    return redirect(url_for("auth.login"))


@auth.route("/auth/account", methods=["GET", "POST"])
@auth.route("/account", methods=["GET", "POST"])
def account():
    profile_form = ProfileSettingsForm(obj=current_user)
    notification_form = NotificationPreferencesForm(data={
        "notify_case_updates": current_user.notify_case_updates,
        "notify_evidence_analysis": current_user.notify_evidence_analysis,
        "notify_team_activity": current_user.notify_team_activity,
        "notify_system_alerts": current_user.notify_system_alerts,
    })
    if profile_form.validate_on_submit():
        try:
            changed = update_profile(current_user, profile_form.display_name.data, profile_form.email.data)
        except ProfileUpdateError as exc:
            flash(str(exc), "error")
        else:
            record_event("Profile settings updated", "Account", details={"changed_fields": list(changed)})
            flash("Profile settings saved.", "success")
            return redirect(url_for("auth.account"))
    return render_template(
        "auth/account.html", logout_form=LogoutForm(), notification_form=notification_form,
        profile_form=profile_form,
    )


@auth.post("/account/notification-preferences")
def notification_preferences():
    form = NotificationPreferencesForm()
    if not form.validate_on_submit():
        if request.accept_mimetypes.best == "application/json":
            return jsonify({"ok": False, "errors": form.errors}), 400
        flash("Notification preferences could not be saved. Refresh the page and try again.", "error")
        return redirect(url_for("auth.account"))

    values = {
        "notify_case_updates": bool(form.notify_case_updates.data),
        "notify_evidence_analysis": bool(form.notify_evidence_analysis.data),
        "notify_team_activity": bool(form.notify_team_activity.data),
        "notify_system_alerts": bool(form.notify_system_alerts.data),
    }
    for field, value in values.items():
        setattr(current_user, field, value)
    db.session.commit()
    record_event("Notification preferences updated", "Account", details=values)

    if request.accept_mimetypes.best == "application/json":
        return jsonify({"ok": True, "preferences": values})
    flash("Notification preferences saved.", "success")
    return redirect(url_for("auth.account"))


@auth.route("/auth/change-password", methods=["GET", "POST"])
@auth.route("/account/change-password", methods=["GET", "POST"])
def change_password():
    form = ChangePasswordForm()
    if form.validate_on_submit():
        if not current_user.check_password(form.current_password.data):
            flash("The current password is incorrect.", "error")
        elif form.new_password.data != form.confirm_password.data:
            flash("The new passwords do not match.", "error")
        elif current_user.check_password(form.new_password.data):
            flash("The new password must differ from the current password.", "error")
        else:
            try:
                validate_password(
                    form.new_password.data,
                    username=current_user.username,
                    email=current_user.email or "",
                )
            except ValueError as exc:
                flash(str(exc), "error")
            else:
                current_user.set_password(form.new_password.data)
                current_user.must_change_password = False
                current_user.failed_login_attempts = 0
                current_user.locked_until = None
                current_user.session_version += 1
                db.session.commit()
                session["session_version"] = current_user.session_version
                session["last_activity"] = utc_now().timestamp()
                record_event("Password changed", "Authentication")
                flash("Your password was changed. Other sessions are now invalid.", "success")
                return redirect(url_for("auth.account"))
    return render_template("auth/change_password.html", form=form)
