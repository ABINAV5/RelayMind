"""Speech-to-text with OpenAI (``gpt-4o-mini-transcribe``, falling back to ``whisper-1``).

Accuracy on names and codes ("Lakshmi Chemicals", "HSN 2905", "Madhavi, extension 305")
comes from a short VOCABULARY HINT: the organisation's own names (vendors, people, systems,
topics) taken from its memory. The audio itself is never stored.
"""

from __future__ import annotations

import logging
import re
import time
from difflib import SequenceMatcher

import openai
from openai import OpenAI

from app.config import Settings, get_settings
from app.llm.openai_client import LLMError

logger = logging.getLogger(__name__)

MAX_AUDIO_BYTES = 10 * 1024 * 1024  # ~10 MB ≈ several minutes of speech
FALLBACK_MODEL = "whisper-1"
MAX_HINT_CHARS = 700  # transcription prompts are short; keep the most useful words


def build_hint(organization: str, department: str, topics: list[str], names: list[str]) -> str:
    """A short context sentence + vocabulary list for the transcription model."""
    seen: set[str] = set()
    words: list[str] = []
    for w in [*names, *topics]:
        key = w.strip().lower()
        if key and key not in seen:
            seen.add(key)
            words.append(w.strip())
    hint = f"{organization}, {department} team handover. Names and terms: "
    for w in words:
        if len(hint) + len(w) + 2 > MAX_HINT_CHARS:
            break
        hint += w + ", "
    return hint.rstrip(", ") + "."


def correct_names(text: str, names: list[str], threshold: float = 0.85) -> str:
    """Fix near-miss spellings of known MULTI-WORD names ("Ready Logistics" -> "Reddy Logistics").

    Only names of 2+ words are used, and only spans of the same length that are very similar,
    so ordinary words are never "corrected".
    """
    candidates = sorted({n.strip() for n in names if len(n.split()) >= 2 and len(n) >= 8},
                        key=len, reverse=True)
    for name in candidates:
        n_words = len(name.split())
        tokens = re.findall(r"\S+", text)
        for i in range(len(tokens) - n_words + 1):
            span_tokens = tokens[i:i + n_words]
            trail = re.search(r"[.,;:!?]+$", span_tokens[-1])
            span = " ".join(span_tokens)
            core = span[: len(span) - len(trail.group(0))] if trail else span
            if core.lower() == name.lower():
                continue
            if SequenceMatcher(None, core.lower(), name.lower()).ratio() >= threshold:
                text = text.replace(span, name + (trail.group(0) if trail else ""), 1)
                break
    return text


class Transcriber:
    def __init__(self, settings: Settings | None = None, timeout: float = 60.0) -> None:
        self.settings = settings or get_settings()
        self.models = [self.settings.openai_transcribe_model, FALLBACK_MODEL]
        self._client = OpenAI(api_key=self.settings.openai_api_key, timeout=timeout, max_retries=0)

    def transcribe(self, audio: bytes, filename: str, mime: str, language: str | None = None,
                   hint: str | None = None) -> str:
        """Return the text spoken in ``audio``.

        Args:
            language: ISO-639-1 code ("en", "hi", "te"...) or None to auto-detect (best for
                mixed Hindi-English speech).
            hint: vocabulary hint (see ``build_hint``).
        Raises:
            LLMError: if every model failed.
        """
        last: Exception | None = None
        for model in self.models:
            for attempt in (1, 2):
                try:
                    kwargs = {"model": model, "file": (filename, audio, mime), "temperature": 0.0}
                    if language:
                        kwargs["language"] = language
                    if hint:
                        kwargs["prompt"] = hint
                    result = self._client.audio.transcriptions.create(**kwargs)
                    return (getattr(result, "text", "") or "").strip()
                except (openai.BadRequestError, openai.NotFoundError, openai.PermissionDeniedError) as exc:
                    last = exc
                    logger.warning("Transcription with %s rejected: %s", model, exc)
                    break  # try the fallback model
                except Exception as exc:  # rate limit, timeout, network
                    last = exc
                    logger.warning("Transcription with %s failed (attempt %d): %s", model, attempt, exc)
                    time.sleep(1.0)
        if isinstance(last, openai.AuthenticationError):
            raise LLMError("The speech service rejected the API key.")
        raise LLMError("Couldn't transcribe the recording right now. Please try again or type.")
