"""Development entry point for MedForensics AI."""

import os
import argparse

from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402 - configuration is loaded before app import


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run MedForensics AI development server")
    parser.add_argument("--lan", action="store_true", help="bind to all interfaces for a trusted LAN demo")
    args = parser.parse_args()
    if args.lan:
        os.environ.setdefault("APP_ENV", "lan")
    runtime_application = create_app()
    host = "0.0.0.0" if args.lan else os.environ.get("MEDFORENSICS_HOST", os.environ.get("HOST", os.environ.get("FLASK_HOST", "127.0.0.1")))
    runtime_application.run(
        host=host,
        port=int(os.environ.get("MEDFORENSICS_PORT", os.environ.get("PORT", os.environ.get("FLASK_PORT", "5077")))),
        debug=False if args.lan else runtime_application.config["DEBUG"],
    )
else:
    # Flask/WSGI import target; command-line execution builds after parsing mode.
    application = create_app()
