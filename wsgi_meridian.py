"""WSGI import target for the standalone Meridian website."""
from meridian_app import create_meridian_app

application = create_meridian_app()
