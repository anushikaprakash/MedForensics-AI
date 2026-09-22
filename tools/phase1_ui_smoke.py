"""Disposable loopback-only visual QA instance; never opens the user's DB.

Run explicitly with python -B -m tools.phase1_ui_smoke. Stop with Ctrl+C.
The displayed credentials belong ONLY to its new synthetic temporary database.
"""
from pathlib import Path
import secrets
import tempfile


def build():
    from app import create_app
    from app.extensions import db
    from app.models import User
    from app.demo import setup_demo
    directory=Path(tempfile.mkdtemp(prefix="medforensics-phase1-ui-"))
    application=create_app({"TESTING":True,"SECRET_KEY":secrets.token_hex(32),"WTF_CSRF_ENABLED":True,
        "SQLALCHEMY_DATABASE_URI":f"sqlite:///{(directory/'visual.db').as_posix()}",
        "UPLOAD_FOLDER":str(directory/"uploads"),"RATELIMIT_ENABLED":False})
    password=secrets.token_urlsafe(24)
    with application.app_context():
        db.create_all()
        user=User(username="visual-tester",display_name="Synthetic UI Tester",role="Administrator",is_active=True)
        user.set_password(password); db.session.add(user); db.session.commit()
        result=setup_demo(user,complete=True,with_fake_ai=True)
        print(f"Synthetic QA database: {directory}; case: {result['case'].id}",flush=True)
    print(f"Temporary QA sign-in: visual-tester / {password}",flush=True)
    return application


if __name__=="__main__":
    build().run(host="127.0.0.1",port=5099,debug=False,use_reloader=False)
