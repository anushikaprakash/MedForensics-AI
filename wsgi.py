"""WSGI application import used by production servers."""

from app import create_app


application = create_app()
