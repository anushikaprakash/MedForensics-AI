"""Render an authenticated, read-only dashboard preview for pixel QA."""

import os
import re
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from app import create_app  # noqa: E402
from app.models import User  # noqa: E402


application = create_app()
with application.app_context():
    user = User.query.filter_by(username=os.environ.get("MF_UI_USERNAME", "admin")).one()

with application.test_client() as client:
    with client.session_transaction() as session:
        session["_fresh"] = True
        session["_user_id"] = str(user.id)
        session["session_version"] = user.session_version
        session["last_activity"] = time.time()
    response = client.get("/")
    if response.status_code != 200:
        raise SystemExit(f"Dashboard render failed with HTTP {response.status_code}: {response.headers.get('Location', '')}")
    html = response.get_data(as_text=True)

static_root = (ROOT / "app" / "static").resolve()
static_uri = static_root.as_uri()
css = (static_root / "css" / "medforensics-v2.css").read_text(encoding="utf-8")
css = css.replace('url("../images/', f'url("{static_uri}/images/')

html = html.replace('/static/', f"{static_uri}/")
html = re.sub(r'<link rel="stylesheet" href="[^"]*medforensics-v2\.css[^"]*">', f"<style>{css}</style>", html)
html = re.sub(r'<script src="[^"]*theme-init\.js[^"]*"></script>', "", html)
html = re.sub(r'<script src="[^"]*dashboard\.js[^"]*" defer></script>', f'<script src="{static_uri}/js/dashboard.js" defer></script>', html)
html = re.sub(r'<script src="[^"]*workflow-controls\.js[^"]*" defer></script>', "", html)

output = ROOT / "outputs" / "approved-ui-live" / "dashboard-qa.html"
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(html, encoding="utf-8")
print(output)
