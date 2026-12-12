import os
from pathlib import Path

_temproot = Path(__file__).resolve().parents[1] / ".pytest_temp"
_temproot.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("PYTEST_DEBUG_TEMPROOT", str(_temproot))

import pytest

from app import create_app
from app.extensions import db
from app.models import User, utc_now


TEST_USERNAME = "test-admin"
TEST_PASSWORD = "Harbor Quartz 47! Beacon"


def create_test_admin() -> User:
    user = User(
        username=TEST_USERNAME,
        display_name="Test Administrator",
        role="Administrator",
        is_active=True,
    )
    user.set_password(TEST_PASSWORD)
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture
def app(tmp_path):
    database_path = tmp_path / "phase5-test.db"
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-only-secret",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "FORENSIC_ACQUISITION_ROOT": str(tmp_path / "forensic-acquisitions"),
            "WTF_CSRF_ENABLED": False,
        }
    )
    with application.app_context():
        db.create_all()
        create_test_admin()
        yield application
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture
def client(app):
    test_client = app.test_client()
    response = test_client.post(
        "/auth/login", data={"username": TEST_USERNAME, "password": TEST_PASSWORD}
    )
    assert response.status_code == 302
    return test_client


@pytest.fixture
def unauthenticated_client(app):
    return app.test_client()
