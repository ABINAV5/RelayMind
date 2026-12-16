"""Hindsight memory wrapper — the single place RelayMind talks to Hindsight.

Design:
- One shared memory bank per team (``HINDSIGHT_BANK_ID``, e.g. ``accounts-team``).
  The Interviewer writes to it; the Answerer and Updater read from it.
- Every fact is stored with **metadata** (who said it, session, date, topic,
  entity) so answers can always cite their source, and with **tags** so we can
  filter server-side (Hindsight filters on tags, not on metadata).
- All SDK errors are converted to :class:`MemoryError_` with a clear message.

Findings from the Phase 1 checks (see scripts/memory_checks.py) that shape this API:
- ``observation`` memories (Hindsight's consolidated summaries) carry NO metadata,
  while ``world``/``experience`` facts keep ours. Recall therefore defaults to
  ``CITABLE_TYPES`` so every result can be cited ("Suresh · Session 4").
- ``scores.final`` is rank-based (top result is always 1.0, even for an unrelated
  question), so it can't decide "I don't know". ``scores.semantic`` is an absolute
  similarity (~0.75+ related, <=0.55 unrelated in our tests) and is exposed as
  ``Memory.semantic`` for a first relevance filter; the Answerer still asks the
  LLM whether the facts actually answer the question.

SDK reference: https://hindsight.ai/oss/sdks/python
"""

from __future__ import annotations

import contextlib
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from aiohttp import ClientResponseError
from hindsight_client import Hindsight
from hindsight_client_api.exceptions import ApiException

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

# Memory types that keep our metadata and can therefore be cited.
CITABLE_TYPES = ["world", "experience"]


class MemoryError_(RuntimeError):
    """Raised when a Hindsight operation fails (trailing underscore avoids the builtin)."""


def _status(exc: Exception) -> int | None:
    """HTTP status from either SDK error type (generated API client or aiohttp)."""
    if isinstance(exc, (ApiException, ClientResponseError)):
        return exc.status
    return None


def _describe(exc: Exception, action: str) -> str:
    """Turn an SDK error into a short, user-facing message."""
    status = _status(exc)
    if status in (401, 403):
        return f"{action}: Hindsight rejected the API key ({status}). Check HINDSIGHT_API_KEY in .env."
    if status is not None:
        return f"{action}: Hindsight returned HTTP {status}."
    return f"{action}: memory service unreachable ({type(exc).__name__}: {exc})."


@dataclass
class FactSource:
    """Who said a fact, and when — used for source attribution."""

    person: str
    session: int | None = None
    date: str | None = None  # ISO date, e.g. "2026-11-20"
    topic: str | None = None
    entity: str | None = None

    def to_metadata(self) -> dict[str, str]:
        """Hindsight metadata must be ``dict[str, str]``; drop empty values."""
        raw = {
            "person": self.person,
            "session": str(self.session) if self.session is not None else None,
            "date": self.date,
            "topic": self.topic,
            "entity": self.entity,
        }
        return {k: v for k, v in raw.items() if v}

    def to_tags(self) -> list[str]:
        """Tags used for server-side filtering, e.g. ``person:suresh``."""
        tags = [f"person:{self.person.lower()}"]
        if self.session is not None:
            tags.append(f"session:{self.session}")
        if self.topic:
            tags.append(f"topic:{self.topic.lower()}")
        if self.entity:
            tags.append(f"entity:{self.entity.lower()}")
        return tags


@dataclass
class Memory:
    """A recalled memory, simplified for the rest of the app."""

    id: str
    text: str
    type: str | None
    metadata: dict[str, str] = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)
    score: float | None = None  # rank-based, relative within one query
    semantic: float | None = None  # absolute semantic similarity (0..1)

    @property
    def source_label(self) -> str:
        """Human-readable source, e.g. ``Suresh · Session 4 · 2026-11-20``."""
        parts = [self.metadata.get("person", "Unknown")]
        if self.metadata.get("session"):
            parts.append(f"Session {self.metadata['session']}")
        if self.metadata.get("date"):
            parts.append(self.metadata["date"])
        return " · ".join(parts)


def _split_entities(value: object) -> list[str]:
    """Hindsight returns entities as a list (recall) or a comma-separated string (list)."""
    if not value:
        return []
    items = value.split(",") if isinstance(value, str) else value
    return [str(e).strip() for e in items if str(e).strip()]


class MemoryStore:
    """High-level Hindsight operations used by the agents."""

    def __init__(self, settings: Settings | None = None, bank_id: str | None = None) -> None:
        """Open a connection to one memory bank.

        Args:
            settings: App settings (defaults to the loaded ``.env``).
            bank_id: The team's bank. Each organisation's team has its own bank,
                which is what keeps one organisation's knowledge invisible to
                another. Defaults to ``HINDSIGHT_BANK_ID`` (scripts and demo).
        """
        self.settings = settings or get_settings()
        self.bank_id = bank_id or self.settings.hindsight_bank_id
        self._client = Hindsight(
            base_url=self.settings.hindsight_url,
            api_key=self.settings.hindsight_api_key,
            timeout=120.0,
        )

    # ------------------------------------------------------------------ bank
    def ensure_bank(self, name: str | None = None, mission: str | None = None) -> None:
        """Create the team memory bank if it does not exist yet (idempotent).

        ``mission`` tells Hindsight what this bank is about (it guides fact extraction).
        """
        try:
            self._client.create_bank(
                bank_id=self.bank_id,
                name=name or "Accounts Payable team knowledge",
                mission=mission or (
                    "Preserve the tribal knowledge of the Accounts Payable team of a "
                    "pharma company in Hyderabad: vendor quirks, GST/HSN rules, "
                    "payment processes, deadlines, systems and contacts."
                ),
            )
        except Exception as exc:
            # 409 / "already exists" is fine — the bank is ready.
            if _status(exc) == 409 or "exist" in str(exc).lower():
                return
            raise MemoryError_(_describe(exc, f"Could not create memory bank '{self.bank_id}'")) from exc

    def ping(self) -> None:
        """Check the server is reachable and the key can use the memory API.

        A missing bank (404) still counts as healthy: it is created on first use.
        """
        try:
            self._client.list_memories(self.bank_id, limit=1)
        except Exception as exc:
            if _status(exc) == 404:
                return
            raise MemoryError_(_describe(exc, "Memory check failed")) from exc

    # ---------------------------------------------------------------- store
    def store_fact(
        self,
        content: str,
        source: FactSource,
        context: str | None = None,
        document_id: str | None = None,
        timestamp: datetime | None = None,
        wait: bool = True,
    ) -> None:
        """Store a piece of knowledge in Hindsight.

        Hindsight runs LLM fact extraction on ``content``, so this call can take
        a few seconds.

        Args:
            content: The raw text (e.g. an interview answer).
            source: Who said it / when, saved as metadata + tags.
            context: Short description, e.g. "AP handover interview, session 4".
            document_id: Optional id; re-using it replaces the previous version.
            timestamp: When the fact was stated (defaults to now).
            wait: If False, return as soon as Hindsight has queued the text
                (``retain_async``); extraction finishes in the background a few
                seconds later. Used by the live interview to keep turns fast.
        """
        try:
            self._client.retain(
                bank_id=self.bank_id,
                content=content,
                context=context,
                timestamp=timestamp or datetime.now(),
                document_id=document_id,
                metadata=source.to_metadata(),
                tags=source.to_tags(),
                retain_async=not wait,
            )
        except Exception as exc:
            raise MemoryError_(_describe(exc, "Could not save to memory")) from exc

    # --------------------------------------------------------------- recall
    def recall(
        self,
        query: str,
        tags: list[str] | None = None,
        max_tokens: int = 2048,
        budget: str = "mid",
        types: list[str] | None = CITABLE_TYPES,
    ) -> list[Memory]:
        """Find memories relevant to ``query`` by meaning (not keywords).

        Args:
            query: Natural-language question.
            tags: Only return memories with these tags (e.g. ``["entity:lakshmi chemicals"]``).
            max_tokens: Upper bound on returned memory text.
            budget: Search effort: ``low`` | ``mid`` | ``high``.
            types: Memory types to include. Defaults to citable facts only;
                pass ``None`` to also get consolidated observations.

        Returns an empty list if the bank does not exist yet.
        """
        try:
            response = self._client.recall(
                bank_id=self.bank_id,
                query=query,
                max_tokens=max_tokens,
                budget=budget,
                tags=tags,
                types=types,
            )
        except Exception as exc:
            if _status(exc) == 404:  # bank not created yet -> nothing remembered
                return []
            raise MemoryError_(_describe(exc, "Could not search memory")) from exc

        return [self._to_memory(r) for r in (response.results or [])]

    # ----------------------------------------------------------------- list
    def list_facts(self, page_size: int = 500) -> list[Memory]:
        """Every citable fact in the bank (no search; used for topic coverage).

        Returns an empty list if the bank does not exist yet.
        """
        facts: list[Memory] = []
        offset = 0
        try:
            while True:
                page = self._client.list_memories(self.bank_id, limit=page_size, offset=offset)
                for item in page.items or []:
                    if item.fact_type in CITABLE_TYPES and (item.state or "valid") == "valid":
                        facts.append(Memory(
                            id=item.id, text=item.text, type=item.fact_type,
                            metadata=dict(item.metadata or {}), tags=list(item.tags or []),
                            entities=_split_entities(item.entities),
                        ))
                offset += page_size
                if offset >= (page.total or 0):
                    return facts
        except Exception as exc:
            if _status(exc) == 404:
                return []
            raise MemoryError_(_describe(exc, "Could not list memories")) from exc

    # ------------------------------------------------------------- reflect
    def reflect(self, query: str, context: str | None = None, budget: str = "low") -> str:
        """Ask Hindsight to reason over the whole bank and return an answer."""
        try:
            response = self._client.reflect(
                bank_id=self.bank_id, query=query, context=context, budget=budget
            )
        except Exception as exc:
            raise MemoryError_(_describe(exc, "Memory reflection failed")) from exc
        return response.text or ""

    def delete_bank(self) -> None:
        """Delete the whole bank (used for test banks only)."""
        try:
            self._client.delete_bank(self.bank_id)
        except Exception as exc:
            raise MemoryError_(_describe(exc, f"Could not delete bank '{self.bank_id}'")) from exc

    def close(self) -> None:
        """Close the underlying HTTP session."""
        with contextlib.suppress(Exception):  # best-effort
            self._client.close()

    def __enter__(self) -> MemoryStore:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    # -------------------------------------------------------------- helpers
    @staticmethod
    def _to_memory(result: Any) -> Memory:
        scores = getattr(result, "scores", None)
        final = getattr(scores, "final", None)
        semantic = getattr(scores, "semantic", None)
        return Memory(
            id=result.id,
            text=result.text,
            type=result.type,
            metadata=dict(result.metadata or {}),
            tags=list(result.tags or []),
            entities=_split_entities(result.entities),
            score=final,
            semantic=semantic,
        )
