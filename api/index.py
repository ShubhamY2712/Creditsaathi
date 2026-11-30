"""Vercel entry point for the online copy of the backend (the laptop uses uvicorn instead)."""
from backend.app.db import init_db
from backend.app.main import app  # noqa: F401  (Vercel serves this ASGI app)

init_db()  # serverless functions may skip the startup event, so create the table here
