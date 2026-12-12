"""Create a signed local QA session without changing users or passwords."""

import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from flask.sessions import SecureCookieSessionInterface

load_dotenv()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app  # noqa: E402
from app.models import User  # noqa: E402


application = create_app()
with application.app_context():
    username = os.environ.get("MF_UI_USERNAME", "admin")
    user = User.query.filter_by(username=username).one()
    serializer = SecureCookieSessionInterface().get_signing_serializer(application)
    if serializer is None:
        raise SystemExit("A configured SECRET_KEY is required for visual QA.")
    print(serializer.dumps({
        "_fresh": True,
        "_user_id": str(user.id),
        "last_activity": time.time(),
        "session_version": user.session_version,
    }))
