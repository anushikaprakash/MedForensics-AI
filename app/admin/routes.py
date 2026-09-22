"""Administrator-only web routes."""

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.extensions import db
from app.models import Case, CaseAssignment, User
from app.security.audit import record_event

from . import admin
from .forms import ActionForm, AssignmentForm, PasswordResetForm, UserCreateForm, UserEditForm
from .services import AdminServiceError, create_user, remove_assignment, reset_password, save_assignment, update_user


def _get(model, record_id):
    record = db.session.get(model, record_id)
    if record is None:
        abort(404)
    return record


@admin.get("/users")
def users():
    from sqlalchemy import or_
    query = request.args.get('q', '').strip()[:80]
    statement = db.select(User)
    if query:
        pattern = '%' + query.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        statement = statement.where(or_(User.username.ilike(pattern, escape='\\'), User.display_name.ilike(pattern, escape='\\')))
    page = db.paginate(statement.order_by(User.username), page=request.args.get('page', 1, type=int),
                       per_page=25, max_per_page=25, error_out=False)
    return render_template("admin/users.html", users=page.items, page=page, query=query)


@admin.get("/readiness")
def readiness():
    """Administrator-only, secret-free release readiness summary."""
    from app.security.routes import readiness_checks
    return render_template("security/status.html", checks=readiness_checks())


@admin.route("/users/new", methods=["GET", "POST"])
def user_new():
    form = UserCreateForm()
    if form.validate_on_submit():
        try:
            user = create_user(form.data, current_user)
        except AdminServiceError as exc:
            flash(str(exc), "error")
        else:
            record_event("User created", "Administration", target_type="User", target_id=user.id, target_reference=user.username)
            flash(f"Account {user.username} was created.", "success")
            return redirect(url_for("admin.user_detail", user_id=user.id))
    return render_template("admin/user_form.html", form=form, heading="Create user")


@admin.get("/users/<int:user_id>")
def user_detail(user_id):
    user = _get(User, user_id)
    assignments = db.session.scalars(
        db.select(CaseAssignment).where(CaseAssignment.user_id == user.id).order_by(CaseAssignment.assigned_at.desc())
    ).all()
    return render_template("admin/user_detail.html", user=user, assignments=assignments, reset_form=PasswordResetForm(), action_form=ActionForm())


@admin.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
def user_edit(user_id):
    user = _get(User, user_id)
    original_role = user.role
    original_active = user.is_active
    form = UserEditForm(obj=user)
    if form.validate_on_submit():
        try:
            update_user(user, form.data, current_user)
        except AdminServiceError as exc:
            flash(str(exc), "error")
        else:
            action = "User role changed" if original_role != user.role else (
                "User activated" if not original_active and user.is_active else (
                    "User deactivated" if original_active and not user.is_active else "User updated"
                )
            )
            record_event(action, "Administration", target_type="User", target_id=user.id, target_reference=user.username)
            flash("Account settings were updated.", "success")
            return redirect(url_for("admin.user_detail", user_id=user.id))
    return render_template("admin/user_form.html", form=form, heading=f"Edit {user.username}", user=user)


@admin.post("/users/<int:user_id>/reset-password")
def user_reset_password(user_id):
    user = _get(User, user_id)
    form = PasswordResetForm()
    if form.validate_on_submit():
        try:
            reset_password(user, form.new_password.data)
        except ValueError as exc:
            flash(str(exc), "error")
        else:
            record_event("Password reset", "Administration", target_type="User", target_id=user.id, target_reference=user.username)
            flash("Temporary password set; the user must change it at next sign-in.", "success")
    return redirect(url_for("admin.user_detail", user_id=user.id))


@admin.post("/users/<int:user_id>/activate")
def user_activate(user_id):
    user = _get(User, user_id)
    if not ActionForm().validate_on_submit():
        abort(400)
    if not user.is_active:
        user.is_active = True
        user.session_version += 1
        db.session.commit()
        record_event("User activated", "Administration", target_type="User", target_id=user.id, target_reference=user.username)
        flash("Account activated.", "success")
    return redirect(url_for("admin.user_detail", user_id=user.id))


@admin.post("/users/<int:user_id>/deactivate")
def user_deactivate(user_id):
    user = _get(User, user_id)
    if not ActionForm().validate_on_submit():
        abort(400)
    try:
        update_user(
            user,
            {"display_name": user.display_name, "email": user.email or "", "role": user.role, "is_active": False},
            current_user,
        )
    except AdminServiceError as exc:
        flash(str(exc), "error")
    else:
        record_event("User deactivated", "Administration", target_type="User", target_id=user.id, target_reference=user.username)
        flash("Account deactivated and its sessions invalidated.", "success")
    return redirect(url_for("admin.user_detail", user_id=user.id))


@admin.post("/users/<int:user_id>/unlock")
def user_unlock(user_id):
    from app.auth.services import unlock_user
    user = _get(User, user_id)
    if not ActionForm().validate_on_submit():
        abort(400)
    unlock_user(user)
    record_event("User unlocked", "Administration", target_type="User", target_id=user.id, target_reference=user.username)
    flash("Account lockout cleared.", "success")
    return redirect(url_for("admin.user_detail", user_id=user.id))


def _assignment_choices(form):
    users = db.session.scalars(db.select(User).where(User.is_active.is_(True)).order_by(User.username)).all()
    form.user_id.choices = [(user.id, f"{user.display_name} ({user.username})") for user in users]


@admin.route("/cases/<int:case_id>/assignments", methods=["GET", "POST"])
def case_assignments(case_id):
    case = _get(Case, case_id)
    form = AssignmentForm()
    _assignment_choices(form)
    if form.validate_on_submit():
        assignment = save_assignment(case.id, form.user_id.data, form.access_level.data, current_user.id)
        record_event(
            "Case assignment saved", "Authorization", case_id=case.id,
            target_type="CaseAssignment", target_id=assignment.id,
            details={"access_level": assignment.access_level, "assigned_user_id": assignment.user_id},
        )
        flash("Case assignment saved.", "success")
        return redirect(url_for("admin.case_assignments", case_id=case.id))
    assignments = db.session.scalars(
        db.select(CaseAssignment).where(CaseAssignment.case_id == case.id).order_by(CaseAssignment.is_active.desc(), CaseAssignment.assigned_at.desc())
    ).all()
    return render_template("admin/assignments.html", case=case, assignments=assignments, form=form, action_form=ActionForm())


@admin.post("/cases/<int:case_id>/assignments/<int:assignment_id>/remove")
def assignment_remove(case_id, assignment_id):
    assignment = _get(CaseAssignment, assignment_id)
    if assignment.case_id != case_id:
        abort(404)
    if not ActionForm().validate_on_submit():
        abort(400)
    try:
        remove_assignment(assignment)
    except AdminServiceError as exc:
        flash(str(exc), "error")
    else:
        record_event(
            "Case assignment removed", "Authorization", case_id=case_id,
            target_type="CaseAssignment", target_id=assignment.id,
        )
        flash("Case assignment removed.", "success")
    return redirect(url_for("admin.case_assignments", case_id=case_id))
