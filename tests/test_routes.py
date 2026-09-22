import pytest

from app.version import APP_VERSION

from app import create_app
from app.extensions import db
from app.models import User


@pytest.fixture
def route_client(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-only-secret",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'routes.db').as_posix()}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
        }
    )
    with app.app_context():
        db.create_all()
        user = User(username="route-admin", display_name="Route Administrator", role="Administrator", is_active=True)
        user.set_password("Copper Meadow 58! Signal")
        db.session.add(user)
        db.session.commit()
    client = app.test_client()
    assert client.post("/auth/login", data={"username": "route-admin", "password": "Copper Meadow 58! Signal"}).status_code == 302
    yield client
    with app.app_context():
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


def test_home_page_returns_ok_and_identifies_application(route_client):
    response = route_client.get("/")

    assert response.status_code == 200
    assert b"MedForensics AI" in response.data


def test_health_route_returns_expected_payload(route_client):
    response = route_client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {
        "status": "ok",
        "application": "MedForensics AI",
        "version": APP_VERSION,
    }


def test_unknown_route_returns_custom_404(route_client):
    response = route_client.get("/route-that-does-not-exist")

    assert response.status_code == 404
    assert b"Page not found" in response.data
