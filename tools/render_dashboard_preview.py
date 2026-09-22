"""Render existing authorized records for visual QA without mutating the database."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from flask import render_template
from flask_login import login_user
from sqlalchemy import text
from app import create_app
from app.extensions import db
from app.models import User
from app.investigation.workflow import command_center

app = create_app()
with app.test_request_context('/'):
    db.session.execute(text('PRAGMA query_only = ON'))
    user = db.session.scalar(db.select(User).where(User.is_active.is_(True), User.role == 'Administrator'))
    if user is None:
        raise SystemExit('No active administrator available for read-only preview.')
    login_user(user)
    html = render_template('index.html', dashboard=command_center(user))
    output = Path('outputs/dashboard-reconstruction/preview.html')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding='utf-8')
    db.session.rollback()
    print('Read-only preview rendered.')
