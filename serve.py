"""Production-like Waitress entry point for Windows and other supported hosts."""

import os

from dotenv import load_dotenv
from waitress import serve


load_dotenv()

from app import create_app  # noqa: E402


if __name__ == "__main__":
    application = create_app()
    from app.monitoring.runtime import start_embedded_worker
    start_embedded_worker(application)
    serve(
        application,
        host=os.environ.get("MEDFORENSICS_HOST", os.environ.get("HOST", os.environ.get("FLASK_HOST", "127.0.0.1"))),
        port=int(os.environ.get("MEDFORENSICS_PORT", os.environ.get("PORT", os.environ.get("FLASK_PORT", "5077")))),
        threads=int(os.environ.get("MEDFORENSICS_WAITRESS_THREADS", os.environ.get("WAITRESS_THREADS", "4"))),
    )
