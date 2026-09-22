import re
from datetime import datetime, timezone

from app import create_app
from app.cases.services import create_case, generate_case_number
from app.extensions import db
from app.models import Case


def valid_case_data(**overrides):
    data = {
        "title": "Synthetic Ransomware Review",
        "hospital_name": "Example Medical Centre (Synthetic)",
        "incident_type": "Ransomware",
        "description": "Synthetic forensic scenario without patient information.",
        "status": "Open",
        "priority": "High",
        "investigator_name": "Test Investigator",
    }
    data.update(overrides)
    return data


def persist_case(**overrides):
    case = create_case(**valid_case_data(**overrides))
    db.session.commit()
    return case


def test_case_model_creation_and_defaults(app):
    with app.app_context():
        case = Case(
            case_number="MF-2026-9001",
            title="Synthetic Case",
            hospital_name="Example Hospital (Synthetic)",
            incident_type="Other",
        )
        db.session.add(case)
        db.session.commit()

        stored = db.session.get(Case, case.id)
        assert stored.status == "Open"
        assert stored.priority == "Medium"
        assert stored.created_at is not None
        assert stored.updated_at is not None
        assert "MF-2026-9001" in repr(stored)


def test_case_number_generation_uses_year_and_increments(app):
    with app.app_context():
        first = generate_case_number(datetime(2031, 1, 1, tzinfo=timezone.utc))
        second = generate_case_number(datetime(2031, 6, 1, tzinfo=timezone.utc))
        db.session.commit()
        assert first == "MF-2031-0001"
        assert second == "MF-2031-0002"


def test_case_numbers_remain_unique_after_deletion(app):
    with app.app_context():
        first = persist_case()
        first_number = first.case_number
        db.session.delete(first)
        db.session.commit()

        second = persist_case(title="Replacement Synthetic Case")
        assert second.case_number != first_number
        assert int(second.case_number.rsplit("-", 1)[1]) > int(first_number.rsplit("-", 1)[1])


def test_cases_list_and_new_form_return_ok(client):
    assert client.get("/cases").status_code == 200
    assert b"No cases found" in client.get("/cases").data
    assert client.get("/cases/new").status_code == 200


def test_valid_case_creation_succeeds_and_detail_renders(app, client):
    response = client.post("/cases/new", data=valid_case_data(), follow_redirects=True)
    assert response.status_code == 200
    assert b"was created successfully" in response.data
    assert b"Detection and Findings" in response.data
    assert b"Case progress" in response.data

    with app.app_context():
        case = db.session.scalar(db.select(Case))
        assert case is not None
        assert case.case_number.startswith(f"MF-{datetime.now(timezone.utc).year}-")
        detail_response = client.get(f"/cases/{case.id}")
        assert detail_response.status_code == 200
        assert case.case_number.encode() in detail_response.data


def test_required_fields_are_rejected_and_values_preserved(app, client):
    response = client.post(
        "/cases/new",
        data=valid_case_data(title="   ", hospital_name="Synthetic Retained Hospital"),
    )
    assert response.status_code == 200
    assert b"Case title is required." in response.data
    assert b"Synthetic Retained Hospital" in response.data
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Case.id))) == 0


def test_invalid_incident_type_is_rejected(app, client):
    response = client.post("/cases/new", data=valid_case_data(incident_type="Invalid"))
    assert b"Not a valid choice." in response.data
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Case.id))) == 0


def test_invalid_status_is_rejected(app, client):
    response = client.post("/cases/new", data=valid_case_data(status="Archived"))
    assert b"Not a valid choice." in response.data
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Case.id))) == 0


def test_invalid_priority_is_rejected(app, client):
    response = client.post("/cases/new", data=valid_case_data(priority="Emergency"))
    assert b"Not a valid choice." in response.data
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Case.id))) == 0


def test_editing_a_case_updates_fields(app, client):
    with app.app_context():
        case_id = persist_case().id

    response = client.post(
        f"/cases/{case_id}/edit",
        data=valid_case_data(title="Updated Synthetic Investigation", priority="Critical"),
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Updated Synthetic Investigation" in response.data
    with app.app_context():
        case = db.session.get(Case, case_id)
        assert case.title == "Updated Synthetic Investigation"
        assert case.priority == "Critical"


def test_updating_status_changes_only_status(app, client):
    with app.app_context():
        case = persist_case()
        case_id, original_title = case.id, case.title

    response = client.post(
        f"/cases/{case_id}/status",
        data={"status": "Resolved"},
        follow_redirects=True,
    )
    assert b"Case status changed to Resolved." in response.data
    with app.app_context():
        case = db.session.get(Case, case_id)
        assert case.status == "Resolved"
        assert case.title == original_title


def test_invalid_status_update_is_rejected(app, client):
    with app.app_context():
        case_id = persist_case().id
    response = client.post(
        f"/cases/{case_id}/status", data={"status": "Invalid"}, follow_redirects=True
    )
    assert b"Not a valid choice." in response.data
    with app.app_context():
        assert db.session.get(Case, case_id).status == "Open"


def test_deleting_with_post_works_and_get_is_blocked(app, client):
    with app.app_context():
        case_id = persist_case().id

    assert client.get(f"/cases/{case_id}/delete").status_code in (404, 405)
    response = client.post(f"/cases/{case_id}/delete", follow_redirects=True)
    assert response.status_code == 200
    assert b"was deleted successfully" in response.data
    with app.app_context():
        assert db.session.get(Case, case_id) is None


def test_missing_case_returns_custom_404(client):
    response = client.get("/cases/999999")
    assert response.status_code == 404
    assert b"requested case could not be found" in response.data


def test_search_matches_case_number_title_and_hospital(app, client):
    with app.app_context():
        target = persist_case(title="Needlepoint Synthetic Review", hospital_name="Azure Clinic (Synthetic)")
        persist_case(title="Separate Synthetic Review", hospital_name="Coral Clinic (Synthetic)")
        number_fragment = target.case_number

    for query in ("Needlepoint", "Azure Clinic", number_fragment):
        response = client.get("/cases", query_string={"search": query})
        assert b"Needlepoint Synthetic Review" in response.data
        assert b"Separate Synthetic Review" not in response.data


def test_status_and_priority_filters_work(app, client):
    with app.app_context():
        persist_case(title="Critical Open Synthetic", status="Open", priority="Critical")
        persist_case(title="Low Closed Synthetic", status="Closed", priority="Low")

    response = client.get("/cases", query_string={"status": "Closed"})
    assert b"Low Closed Synthetic" in response.data
    assert b"Critical Open Synthetic" not in response.data

    response = client.get("/cases", query_string={"priority": "Critical"})
    assert b"Critical Open Synthetic" in response.data
    assert b"Low Closed Synthetic" not in response.data


def test_demo_seed_is_idempotent(app):
    runner = app.test_cli_runner()
    first = runner.invoke(args=["seed-demo"])
    second = runner.invoke(args=["seed-demo"])
    assert first.exit_code == 0
    assert "3 case(s) created" in first.output
    assert second.exit_code == 0
    assert "0 case(s) created" in second.output
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Case.id))) == 3


def test_init_db_command_is_safe_to_repeat(app):
    runner = app.test_cli_runner()
    assert runner.invoke(args=["init-db"]).exit_code == 0
    assert runner.invoke(args=["init-db"]).exit_code == 0


def test_csrf_rejects_unprotected_case_creation(tmp_path, request):
    database_path = tmp_path / "csrf-test.db"
    csrf_app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "csrf-test-only-secret",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "WTF_CSRF_ENABLED": True,
        }
    )

    def close_csrf_database():
        with csrf_app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    request.addfinalizer(close_csrf_database)
    with csrf_app.app_context():
        db.create_all()
        from app.models import User
        csrf_user = User(username="csrf-admin", display_name="CSRF Administrator", role="Administrator", is_active=True)
        csrf_user.set_password("River Lantern 63! Archive")
        db.session.add(csrf_user)
        db.session.commit()
        csrf_user_id = csrf_user.id
    csrf_client = csrf_app.test_client()
    with csrf_client.session_transaction() as session:
        session["_user_id"] = str(csrf_user_id)
        session["_fresh"] = True
        session["session_version"] = 1
        session["last_activity"] = __import__("time").time()

    rejected = csrf_client.post("/cases/new", data=valid_case_data())
    assert rejected.status_code == 400

    page = csrf_client.get("/cases/new")
    match = re.search(rb'name="csrf_token"[^>]+value="([^"]+)"', page.data)
    assert match is not None
