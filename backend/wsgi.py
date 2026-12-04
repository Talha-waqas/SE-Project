"""WSGI entrypoint for Vercel and production servers."""

from __future__ import annotations

from backend.app import create_app

app = create_app()
