"""Isolated browser-QA server for the forensic acquisition page."""

import os
import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY_ROOT))

from app import create_app
from app.extensions import db
from app.models import Case, User


ROOT = Path(os.environ["MF_ACQ_QA_ROOT"])
PORT = int(os.environ.get("MF_ACQ_QA_PORT", "5079"))

app = create_app(
    {
        "TESTING": True,
        "SECRET_KEY": "acquisition-layout-browser-test",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(ROOT / 'qa.db').as_posix()}",
        "UPLOAD_FOLDER": str(ROOT / "uploads"),
        "FORENSIC_ACQUISITION_ROOT": str(ROOT / "acquisitions"),
        "WTF_CSRF_ENABLED": False,
    }
)

with app.app_context():
    db.create_all()
    if db.session.scalar(db.select(User).where(User.username == "acquisition-qa")) is None:
        user = User(
            username="acquisition-qa",
            display_name="Acquisition QA",
            role="Administrator",
            is_active=True,
        )
        user.set_password("Acquisition QA 47! Fixture")
        db.session.add(user)
        db.session.flush()
        db.session.add_all(
            [
                Case(
                    case_number="MF-QA-0001",
                    title="Authorized acquisition layout",
                    hospital_name="Synthetic QA Hospital",
                    incident_type="Other",
                    status="Open",
                    priority="Medium",
                    investigator_name=user.display_name,
                ),
                Case(
                    case_number="MF-QA-0002",
                    title="Secondary selectable investigation",
                    hospital_name="Synthetic QA Hospital",
                    incident_type="Other",
                    status="Open",
                    priority="Low",
                    investigator_name=user.display_name,
                ),
            ]
        )
        db.session.commit()

app.run(host="127.0.0.1", port=PORT, use_reloader=False, threaded=True)
