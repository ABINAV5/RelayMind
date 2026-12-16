"""POST /transcribe — turn a voice recording into text (any logged-in member).

Multipart form: ``audio`` (wav / webm / mp3 / m4a / ogg, max 10 MB) and optional ``language``
(BCP-47 like "hi-IN" or ISO "hi"; empty = auto-detect, best for mixed Hindi-English).
The recording is sent to OpenAI for transcription and is not stored anywhere.
"""

from __future__ import annotations

import logging
import time

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.knowledge_map import entity_counts
from app.api.deps import Principal, TeamContext, require_member
from app.db.database import get_db
from app.db.models import User
from app.llm.openai_client import LLMError
from app.llm.transcribe import MAX_AUDIO_BYTES, Transcriber, build_hint, correct_names
from app.memory.client import MemoryError_, MemoryStore

logger = logging.getLogger(__name__)
router = APIRouter(tags=["voice"])

ALLOWED = {"audio/wav", "audio/x-wav", "audio/wave", "audio/webm", "audio/ogg", "audio/mpeg",
           "audio/mp3", "audio/mp4", "audio/m4a", "audio/x-m4a", "video/webm"}
_HINT_CACHE_SECONDS = 600
_hint_cache: dict[str, tuple[float, list[str]]] = {}


class TranscriptOut(BaseModel):
    text: str
    language: str | None


def memory_names(team: TeamContext) -> list[str]:
    """The most frequent entity names in the team's memory (cached; overridden in tests)."""
    now = time.monotonic()
    cached = _hint_cache.get(team.bank_id)
    if cached and cached[0] > now:
        return cached[1]
    try:
        with MemoryStore(bank_id=team.bank_id) as store:
            names = [n for n, _ in entity_counts(store.list_facts()).most_common(40)]
    except MemoryError_ as exc:
        logger.warning("No vocabulary hint (memory unavailable): %s", exc)
        names = []
    _hint_cache[team.bank_id] = (now + _HINT_CACHE_SECONDS, names)
    return names


def build_transcriber() -> Transcriber:
    return Transcriber()  # overridden in tests


def _iso(language: str | None) -> str | None:
    """'hi-IN' -> 'hi', 'pa-Guru-IN' -> 'pa', '' / 'auto' -> None (auto-detect)."""
    code = (language or "").strip().lower()
    if not code or code == "auto":
        return None
    return code.split("-")[0][:3] or None


@router.post("/transcribe", response_model=TranscriptOut)
async def transcribe(audio: UploadFile = File(...), language: str | None = Form(default=None),
                     principal: Principal = Depends(require_member),
                     db: Session = Depends(get_db)) -> TranscriptOut:
    mime = (audio.content_type or "").split(";")[0].strip().lower()
    if mime not in ALLOWED:
        raise HTTPException(status_code=415, detail="Unsupported audio format. Please record again.")
    data = await audio.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="The recording is too long. Please keep it under ~5 minutes.")
    if len(data) < 1000:
        raise HTTPException(status_code=422, detail="The recording is empty. Please try again.")

    team = principal.team
    members = list(db.scalars(select(User.name).where(User.team_id == team.team_id)))
    names = memory_names(team) + members
    hint = build_hint(team.organization_name, team.dept.label, [t.label for t in team.dept.topics], names)
    iso = _iso(language)
    try:
        text = build_transcriber().transcribe(data, audio.filename or "speech.wav", mime, iso, hint)
    except LLMError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not text:
        raise HTTPException(status_code=422, detail="No speech was recognised. Please speak a little louder.")
    return TranscriptOut(text=correct_names(text, names), language=iso)
