"""Development entry point for the independent Meridian website."""
import os
import argparse
from dotenv import load_dotenv
load_dotenv()
from meridian_app import create_meridian_app  # noqa:E402
if __name__=="__main__":
    parser=argparse.ArgumentParser(description="Run Meridian development server")
    parser.add_argument("--lan",action="store_true",help="bind to all interfaces for a trusted LAN demo")
    args=parser.parse_args()
    if args.lan:
        os.environ.setdefault("APP_ENV","lan")
    runtime_application=create_meridian_app()
    host="0.0.0.0" if args.lan else os.environ.get("MERIDIAN_HOST",os.environ.get("HOST","127.0.0.1"))
    runtime_application.run(host=host,port=int(os.environ.get("MERIDIAN_PORT","5088")),debug=False)
else:
    application=create_meridian_app()
