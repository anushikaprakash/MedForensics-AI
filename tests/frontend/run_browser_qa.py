"""Run browser acceptance against the real app with an isolated saved-data copy.

No application endpoint, source database account or evidence artifact is changed.
The temporary QA account exists only in the copied SQLite database. Credentials
are generated in memory and passed to the browser child through its environment.
"""
import logging
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")
from app import create_app
from app.extensions import db
from app.models import User
from werkzeug.serving import make_server


def main():
    output = ROOT / os.environ.get("MF_UI_OUTPUT", "outputs/frontend-reconstruction")
    output.mkdir(parents=True, exist_ok=True)
    database = ROOT / "tmp/reconstruction/browser-qa.db"
    with sqlite3.connect(f"file:{ROOT / 'instance/medforensics.db'}?mode=ro", uri=True) as source:
        with sqlite3.connect(database) as destination:
            source.backup(destination)
    application = create_app({
        "TESTING": False,
        "DEBUG": False,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database.as_posix()}",
        "SECRET_KEY": secrets.token_urlsafe(40),
        "SESSION_COOKIE_SECURE": False,
        "WTF_CSRF_ENABLED": True,
        "MONITORING_EMBEDDED_WORKER_ENABLED": False,
    })
    password = secrets.token_urlsafe(30)
    with application.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "frontend-verification"))
        if user is None:
            user = User(username="frontend-verification", display_name="Frontend Verification", role="Administrator", is_active=True)
            db.session.add(user)
        user.set_password(password)
        user.must_change_password = False
        db.session.commit()
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    server = make_server("127.0.0.1", 0, application, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    environment = os.environ.copy()
    environment.update(MF_UI_BASE_URL=f"http://127.0.0.1:{server.server_port}",
                       MF_UI_USERNAME="frontend-verification", MF_UI_PASSWORD=password)
    try:
        spec = os.environ.get("MF_UI_SPEC", "browser.spec.cjs")
        result = subprocess.run(["node", str(Path(__file__).with_name(spec)), *sys.argv[1:]], cwd=ROOT, env=environment)
        return result.returncode
    finally:
        server.shutdown()
        thread.join(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
