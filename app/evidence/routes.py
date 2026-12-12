"""Routes for secure Phase 4 evidence management."""

from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, url_for
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from flask_login import current_user

from app.cases.services import create_case, normalized_optional
from app.extensions import db
from app.models import (EVIDENCE_TYPES, INTEGRITY_STATUSES, Case, CaseAssignment, Evidence, ForensicAcquisition, ForensicFinding, FindingEventLink, DetectionRun, ForensicToolRun,
                        MeridianPackageImport, NormalizedEvent, ParsingRun)
from app.security.permissions import can_write_case, case_scope_statement

from .forms import EvidenceActionForm, EvidenceMetadataForm, EvidenceUploadForm, MeridianPackageImportForm
from .meridian_import import MeridianImportError, import_package_to_case, validate_package
from .services import (
    add_audit_log,
    delete_evidence_record,
    evidence_path,
    store_evidence_file,
    verify_evidence_integrity,
)
from .validators import EvidenceValidationError, validate_upload


evidence = Blueprint("evidence", __name__)


def get_case_or_404(case_id: int) -> Case:
    case = db.session.get(Case, case_id)
    if case is None:
        flash("The requested case could not be found.", "error")
        abort(404)
    return case


def get_evidence_or_404(evidence_id: int) -> Evidence:
    item = db.session.get(Evidence, evidence_id)
    if item is None:
        flash("The requested evidence could not be found.", "error")
        abort(404)
    return item


def flash_form_errors(form) -> None:
    for messages in form.errors.values():
        for message in messages:
            flash(message, "error")


def evidence_metadata(form) -> dict:
    return {
        "evidence_type": form.evidence_type.data,
        "source_system": normalized_optional(form.source_system.data),
        "description": normalized_optional(form.description.data),
        "uploaded_by": normalized_optional(form.uploaded_by.data),
        "notes": normalized_optional(form.notes.data),
        "collection_method": normalized_optional(form.collection_method.data),
        "collected_at": form.collected_at.data,
        "acquisition_information": normalized_optional(form.acquisition_information.data),
        "provenance": normalized_optional(form.provenance.data),
    }


@evidence.get("/cases/<int:case_id>/evidence")
def list_evidence(case_id: int):
    case = get_case_or_404(case_id)
    search = request.args.get("search", "").strip()[:255]
    evidence_type = request.args.get("type", "").strip()
    integrity = request.args.get("integrity", "").strip()

    statement = db.select(Evidence).where(Evidence.case_id == case.id)
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        statement = statement.where(
            or_(
                Evidence.evidence_number.ilike(pattern, escape="\\"),
                Evidence.original_filename.ilike(pattern, escape="\\"),
                Evidence.source_system.ilike(pattern, escape="\\"),
            )
        )
    if evidence_type in EVIDENCE_TYPES:
        statement = statement.where(Evidence.evidence_type == evidence_type)
    elif evidence_type:
        flash("The requested evidence-type filter is invalid and was ignored.", "error")
        evidence_type = ""
    if integrity in INTEGRITY_STATUSES:
        statement = statement.where(Evidence.integrity_status == integrity)
    elif integrity:
        flash("The requested integrity filter is invalid and was ignored.", "error")
        integrity = ""

    page = db.paginate(
        statement.order_by(Evidence.uploaded_at.desc(), Evidence.id.desc()),
        page=request.args.get("page", 1, type=int), per_page=25, max_per_page=25,
        error_out=False,
    )
    def page_url(number: int) -> str:
        values = request.args.to_dict(); values["page"] = number
        return url_for("evidence.list_evidence", case_id=case.id, **values)
    # One grouped query for this bounded page, not one query per inventory row.
    latest_ids = db.select(db.func.max(ParsingRun.id)).where(
        ParsingRun.evidence_id.in_([item.id for item in page.items])).group_by(ParsingRun.evidence_id)
    processing = {row.evidence_id: row.status for row in db.session.scalars(
        db.select(ParsingRun).where(ParsingRun.id.in_(latest_ids))).all()}
    return render_template(
        "evidence/list.html",
        case=case,
        evidence_items=page.items,
        page=page,
        page_url=page_url,
        search=search,
        selected_type=evidence_type,
        selected_integrity=integrity,
        evidence_types=EVIDENCE_TYPES,
        integrity_statuses=INTEGRITY_STATUSES,
        processing=processing,
    )


@evidence.route("/cases/<int:case_id>/evidence/upload", methods=["GET", "POST"])
def upload(case_id: int):
    case = get_case_or_404(case_id)
    form = EvidenceUploadForm()
    if form.validate_on_submit():
        try:
            file_metadata = validate_upload(
                form.evidence_file.data,
                current_maximum_size(),
            )
            item = store_evidence_file(
                case.id,
                form.evidence_file.data,
                file_metadata,
                evidence_metadata(form),
            )
        except EvidenceValidationError as error:
            flash(str(error), "error")
        except IntegrityError:
            db.session.rollback()
            flash("A unique evidence number could not be reserved. Please try again.", "error")
        except Exception:
            db.session.rollback()
            flash("The evidence could not be stored safely. No record was created.", "error")
        else:
            flash(f"Evidence {item.evidence_number} uploaded and verified.", "success")
            return redirect(url_for("evidence.detail", evidence_id=item.id))
    elif request.method == "POST":
        flash_form_errors(form)

    return render_template("evidence/upload.html", case=case, form=form)


def current_maximum_size() -> int:
    from flask import current_app

    return int(current_app.config["MAX_CONTENT_LENGTH"])


@evidence.get("/evidence/<int:evidence_id>")
def detail(evidence_id: int):
    from app.monitoring.models import IncidentCandidate
    item = get_evidence_or_404(evidence_id)
    add_audit_log(item, "Viewed", item.uploaded_by, f"Viewed {item.evidence_number} metadata.")
    db.session.commit()
    event_count = db.session.scalar(db.select(db.func.count(NormalizedEvent.id)).where(NormalizedEvent.evidence_id == item.id))
    latest_run = db.session.scalar(db.select(ParsingRun).where(ParsingRun.evidence_id == item.id).order_by(ParsingRun.started_at.desc(), ParsingRun.id.desc()).limit(1))
    related_findings = db.session.scalars(db.select(ForensicFinding).join(FindingEventLink).join(NormalizedEvent)
        .join(DetectionRun, ForensicFinding.detection_run_id == DetectionRun.id).where(
            NormalizedEvent.evidence_id == item.id, ForensicFinding.case_id == item.case_id,
            DetectionRun.is_current.is_(True)).distinct().order_by(ForensicFinding.id.desc()).limit(25)).all()
    from app.forensic_tools.intelligence import evidence_guidance, metadata_view
    metadata_run = db.session.scalar(db.select(ForensicToolRun).where(
        ForensicToolRun.evidence_id == item.id, ForensicToolRun.tool_id == "exiftool",
        ForensicToolRun.status.in_(("Completed", "Completed With Warnings")),
    ).order_by(ForensicToolRun.completed_at.desc(), ForensicToolRun.id.desc()).limit(1))
    acquisition = db.session.scalar(db.select(ForensicAcquisition).where(ForensicAcquisition.evidence_id == item.id))
    incident = db.session.scalar(db.select(IncidentCandidate).where(IncidentCandidate.case_id == item.case_id).order_by(IncidentCandidate.updated_at.desc(), IncidentCandidate.id.desc()))
    return render_template(
        "evidence/detail.html",
        evidence=item,
        verify_form=EvidenceActionForm(),
        delete_form=EvidenceActionForm(),
        parse_form=EvidenceActionForm(),
        event_count=event_count,
        latest_run=latest_run,
        related_findings=related_findings,
        forensic_guidance=evidence_guidance(item),
        metadata=metadata_view(metadata_run) if metadata_run else None,
        metadata_run=metadata_run,
        acquisition=acquisition,
        incident=incident,
    )


@evidence.get("/evidence/<int:evidence_id>/download")
def download(evidence_id: int):
    item = get_evidence_or_404(evidence_id)
    try:
        path = evidence_path(item)
    except ValueError:
        abort(404)
    if not path.is_file():
        item.integrity_status = "Missing"
        db.session.commit()
        flash("The stored evidence file is missing.", "error")
        abort(404)

    add_audit_log(item, "Downloaded", item.uploaded_by, f"Downloaded {item.evidence_number}.")
    db.session.commit()
    return send_file(
        path,
        as_attachment=True,
        download_name=item.original_filename,
        mimetype="application/octet-stream",
        max_age=0,
    )


@evidence.post("/evidence/<int:evidence_id>/verify")
def verify(evidence_id: int):
    item = get_evidence_or_404(evidence_id)
    form = EvidenceActionForm()
    if not form.validate_on_submit():
        flash_form_errors(form)
        return redirect(url_for("evidence.detail", evidence_id=item.id))
    try:
        result = verify_evidence_integrity(item, item.uploaded_by)
    except Exception:
        db.session.rollback()
        flash("Integrity verification could not be completed safely.", "error")
    else:
        category = "success" if result == "Verified" else "error"
        flash(f"Integrity verification result: {result}.", category)
    return redirect(url_for("evidence.detail", evidence_id=item.id))


@evidence.route("/evidence/<int:evidence_id>/edit", methods=["GET", "POST"])
def edit(evidence_id: int):
    item = get_evidence_or_404(evidence_id)
    form = EvidenceMetadataForm(obj=item)
    if form.validate_on_submit():
        import json
        from app.forensic_tools.compatibility import compatible_tool_ids
        for field, value in evidence_metadata(form).items():
            setattr(item, field, value)
        item.compatible_tools_json = json.dumps(compatible_tool_ids(item))
        add_audit_log(
            item,
            "Metadata Updated",
            item.uploaded_by,
            f"Editable metadata updated for {item.evidence_number}.",
        )
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            flash("Evidence metadata could not be updated safely.", "error")
        else:
            flash(f"Evidence {item.evidence_number} metadata updated.", "success")
            return redirect(url_for("evidence.detail", evidence_id=item.id))
    elif request.method == "POST":
        flash_form_errors(form)
    return render_template("evidence/edit.html", evidence=item, form=form)


@evidence.post("/evidence/<int:evidence_id>/delete")
def delete(evidence_id: int):
    item = get_evidence_or_404(evidence_id)
    form = EvidenceActionForm()
    if not form.validate_on_submit():
        flash_form_errors(form)
        return redirect(url_for("evidence.detail", evidence_id=item.id))

    case_id = item.case_id
    evidence_number = item.evidence_number
    try:
        delete_evidence_record(item, item.uploaded_by)
    except Exception:
        flash("Evidence could not be deleted safely.", "error")
        return redirect(url_for("evidence.detail", evidence_id=item.id))

    flash(f"Evidence {evidence_number} was deleted safely.", "success")
    return redirect(url_for("evidence.list_evidence", case_id=case_id))


def _writable_cases():
    candidates = db.session.scalars(
        case_scope_statement(current_user).where(Case.is_archived.is_(False))
        .order_by(Case.created_at.desc(), Case.id.desc())
    ).all()
    return [case for case in candidates if can_write_case(current_user, case.id)]


@evidence.route("/evidence/import-meridian", methods=["GET", "POST"])
def import_meridian():
    """Validate and import an offline Meridian package into a writable case."""
    if current_user.role not in {"Administrator", "Investigator"}:
        abort(403)
    writable_cases = _writable_cases()
    form = MeridianPackageImportForm()
    form.case_id.choices = [(case.id, f"{case.case_number} — {case.title}") for case in writable_cases]

    if request.method == "POST" and request.form.get("destination") == "existing":
        try:
            submitted_case_id = int(request.form.get("case_id", ""))
        except ValueError:
            abort(404)
        selected_case = db.session.get(Case, submitted_case_id)
        if (selected_case is None or selected_case.is_archived
                or not can_write_case(current_user, selected_case.id)):
            abort(404)

    if form.validate_on_submit():
        upload = form.package_file.data
        if not (upload.filename or "").lower().endswith(".zip"):
            flash("Select a Meridian evidence package in ZIP format.", "error")
        else:
            try:
                validated = validate_package(upload.stream)
            except MeridianImportError as error:
                flash(str(error), "error")
            else:
                if form.destination.data == "new":
                    reference = validated["manifest"]["source_run_reference"]
                    try:
                        selected_case = create_case(
                            title=f"Meridian Synthetic Investigation — {reference}",
                            hospital_name="Meridian Care Hospital",
                            incident_type="Other",
                            description="Investigation created from a verified synthetic evidence package.",
                            status="Open", priority="Medium",
                            investigator_name=current_user.display_name,
                        )
                        db.session.flush()
                        db.session.add(CaseAssignment(
                            case_id=selected_case.id, user_id=current_user.id,
                            access_level="Owner", assigned_by_id=current_user.id,
                        ))
                        db.session.commit()
                    except Exception:
                        db.session.rollback()
                        flash("The investigation could not be created safely.", "error")
                        return render_template("evidence/import_meridian.html", form=form,
                                               writable_cases=writable_cases)
                result = import_package_to_case(validated, selected_case, current_user._get_current_object())
                if result["duplicate"]:
                    flash("This package has already been imported into this investigation.", "info")
                elif result["status"] == "COMPLETE":
                    flash("The Meridian evidence package was imported and verified.", "success")
                else:
                    flash("The Meridian package import did not complete successfully.", "error")
                return redirect(url_for("evidence.meridian_import_result", import_id=result["import_id"]))
    elif request.method == "POST":
        flash_form_errors(form)
    return render_template("evidence/import_meridian.html", form=form, writable_cases=writable_cases)


@evidence.get("/evidence/import-meridian/results/<int:import_id>")
def meridian_import_result(import_id: int):
    package_import = db.session.get(MeridianPackageImport, import_id)
    if package_import is None or not can_write_case(current_user, package_import.case_id):
        abort(404)
    return render_template("evidence/meridian_import_result.html", package_import=package_import)
