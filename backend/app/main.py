"""RelayMind backend — FastAPI entry point.

Run from the backend folder:
    uvicorn app.main:app --reload
Interactive API docs: http://127.0.0.1:8000/docs
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import ask, auth, facts, health, interview, knowledge, org, voice
from app.db.database import SessionLocal, init_db, seed_demo_data

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("relaymind")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Make sure tables and demo data exist before serving requests."""
    init_db()
    with SessionLocal() as db:
        seed_demo_data(db)
    yield


app = FastAPI(
    title="RelayMind API",
    description="Knowledge handover agent with persistent memory (Hindsight + OpenAI).",
    version="0.1.0",
    lifespan=lifespan,
)

# The Streamlit frontend calls this API from the server side, but allow browsers too.
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)



@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """Any unhandled error becomes a JSON message the frontend can show (never a stack trace)."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500,
                        content={"detail": "Something went wrong on the server. Please try again."})


app.include_router(health.router)
app.include_router(auth.router)
app.include_router(org.router)
app.include_router(ask.router)
app.include_router(interview.router)
app.include_router(facts.router)
app.include_router(knowledge.router)
app.include_router(voice.router)
