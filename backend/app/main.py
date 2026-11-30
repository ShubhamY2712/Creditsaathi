"""CreditSaathi API. Run: uvicorn app.main:app --reload --port 8000 (from backend/)."""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .db import init_db
from .routes import applicants, meta, summaries
from .scoring import FEATURES, scorer

LABELS = {f["name"]: f["label"] for f in FEATURES["fields"]}


@asynccontextmanager
async def lifespan(_app):
    init_db()
    yield


app = FastAPI(title="CreditSaathi API", version=scorer.config["model_version"], lifespan=lifespan)

origins = [o for o in os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(",") if o]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(RequestValidationError)
async def clear_422(_request: Request, exc: RequestValidationError):
    """Turn Pydantic errors into short sentences the form can show."""
    messages = []
    for err in exc.errors():
        field = err["loc"][-1] if err["loc"] else ""
        label = LABELS.get(field, str(field).replace("_", " ").capitalize())
        ctx = err.get("ctx") or {}
        if err["type"] in ("greater_than_equal", "greater_than"):
            msg = f"{label} must be at least {ctx.get('ge', ctx.get('gt'))}."
        elif err["type"] in ("less_than_equal", "less_than"):
            msg = f"{label} must be at most {ctx.get('le', ctx.get('lt'))}."
        elif err["type"] == "missing":
            msg = f"{label} is required."
        elif err["type"] == "literal_error":
            msg = f"{label} must be one of: {ctx.get('expected')}."
        elif field == "body" or not label:  # a check across several fields
            msg = f"{err['msg'].removeprefix('Value error, ')}."
        else:
            msg = f"{label}: {err['msg'].removeprefix('Value error, ')}."
        messages.append({"field": field, "message": msg})
    return JSONResponse(status_code=422, content={"detail": messages})


@app.exception_handler(Exception)
async def no_stack_traces(_request: Request, _exc: Exception):
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on the server. Try again."})


@app.get("/health")
def health():
    return {"status": "ok", "model_name": scorer.config["model_name"], "model_version": scorer.config["model_version"]}


app.include_router(meta.router)
app.include_router(applicants.router)
app.include_router(summaries.router)
