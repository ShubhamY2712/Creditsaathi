"""Vercel entry point for the online copy of the backend (Vercel's FastAPI preset serves `app`).
The laptop runs the same app with uvicorn from backend/ instead."""
from backend.app.db import init_db
from backend.app.main import app  # noqa: F401

init_db()  # serverless functions may skip the startup event, so create the table here
