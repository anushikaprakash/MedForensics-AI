"""Production-like Waitress entry point for the independent Meridian website."""
import os
from dotenv import load_dotenv
from waitress import serve

load_dotenv()
from meridian_app import create_meridian_app  # noqa: E402

if __name__ == "__main__":
    application = create_meridian_app()
    serve(
        application,
        host=os.environ.get("MERIDIAN_HOST", os.environ.get("HOST", "127.0.0.1")),
        port=int(os.environ.get("MERIDIAN_PORT", os.environ.get("PORT", "5088"))),
        threads=int(os.environ.get("MERIDIAN_WAITRESS_THREADS", os.environ.get("WAITRESS_THREADS", "4"))),
    )
