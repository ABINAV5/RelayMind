"""Google Gemini client with retries and model fallback.

Every LLM call in RelayMind goes through :class:`GeminiClient.generate`, which:

1. Tries the primary model, retrying transient failures (rate limits, 5xx,
   timeouts) with exponential backoff.
2. Falls back to the secondary model if the primary keeps failing.
3. Raises a single :class:`LLMError` with a human-readable message if both
   fail, so API endpoints can return a clean error instead of a traceback.

Quota awareness: when a model reports its quota is exhausted (HTTP 429
RESOURCE_EXHAUSTED, e.g. the free tier's daily request cap), retrying is
pointless. The model is put on a cool-down (the "retry in …" time Google
returns, capped at one hour) and skipped by every call until then, so the
fallback model answers immediately instead of after several failed retries.
"""

from __future__ import annotations

import logging
import re
import time

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

# HTTP status codes worth retrying (rate limit + transient server errors).
_RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}
_DEFAULT_COOLDOWN = 60.0
_MAX_COOLDOWN = 3600.0

# Shared by all clients in the process: a quota-exhausted model stays skipped.
_cooldown_until: dict[str, float] = {}


def _quota_cooldown(exc: genai_errors.APIError) -> float | None:
    """Seconds to skip a model after a quota error, or None if it's not one."""
    if exc.code != 429:
        return None
    message = str(exc)
    if "RESOURCE_EXHAUSTED" not in message and "quota" not in message.lower():
        return None
    match = re.search(r"retry in (?:(\d+)h)?(?:(\d+)m)?([\d.]+)s", message)
    if not match:
        return _DEFAULT_COOLDOWN
    hours, minutes, seconds = (float(g) if g else 0.0 for g in match.groups())
    return min(hours * 3600 + minutes * 60 + seconds, _MAX_COOLDOWN)


class LLMError(RuntimeError):
    """Raised when no Gemini model could produce a response."""


class GeminiClient:
    """Thin wrapper around ``google-genai`` with retry + fallback."""

    def __init__(
        self,
        settings: Settings | None = None,
        max_retries: int = 3,
        base_delay: float = 1.0,
    ) -> None:
        self.settings = settings or get_settings()
        self.models = [self.settings.gemini_primary_model, self.settings.gemini_fallback_model]
        self.max_retries = max_retries
        self.base_delay = base_delay
        self._client = genai.Client(api_key=self.settings.gemini_api_key)

    def ping(self) -> None:
        """Cheap reachability check (model metadata lookup, no tokens used).

        Raises:
            LLMError: If the key is invalid or the primary model is unavailable.
        """
        try:
            self._client.models.get(model=self.models[0])
        except Exception as exc:
            raise LLMError(f"Gemini unreachable: {exc}") from exc

    def generate(
        self,
        prompt: str,
        system: str | None = None,
        temperature: float = 0.2,
        json_output: bool = False,
    ) -> str:
        """Generate text for ``prompt``.

        Args:
            prompt: The user prompt.
            system: Optional system instruction.
            temperature: Sampling temperature (low = factual).
            json_output: If True, ask Gemini to return JSON only.

        Returns:
            The model's text response.

        Raises:
            LLMError: If every model and retry failed.
        """
        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=temperature,
            response_mime_type="application/json" if json_output else None,
        )
        last_error: Exception | None = None
        now = time.monotonic()
        available = [m for m in self.models if _cooldown_until.get(m, 0.0) <= now]
        if not available:
            available = self.models  # everything cooling down: try anyway

        for model in available:
            for attempt in range(1, self.max_retries + 1):
                try:
                    response = self._client.models.generate_content(
                        model=model, contents=prompt, config=config
                    )
                    text = (response.text or "").strip()
                    if not text:
                        raise LLMError(f"{model} returned an empty response")
                    return text
                except genai_errors.APIError as exc:
                    last_error = exc
                    cooldown = _quota_cooldown(exc)
                    if cooldown is not None:
                        _cooldown_until[model] = time.monotonic() + cooldown
                        logger.warning("Gemini %s quota exhausted, skipping it for %.0fs", model, cooldown)
                        break
                    if exc.code not in _RETRYABLE_STATUS:
                        # Bad request / auth / unknown model: retrying won't help,
                        # move straight to the fallback model.
                        logger.warning("Gemini %s failed (%s): %s", model, exc.code, exc.message)
                        break
                    logger.warning("Gemini %s attempt %d failed (%s), retrying", model, attempt, exc.code)
                except LLMError as exc:
                    last_error = exc
                    logger.warning("%s (attempt %d)", exc, attempt)
                except Exception as exc:  # network errors, timeouts
                    last_error = exc
                    logger.warning("Gemini %s attempt %d error: %s", model, attempt, exc)

                if attempt < self.max_retries:
                    time.sleep(self.base_delay * 2 ** (attempt - 1))

            logger.warning("Falling back from model %s", model)

        if isinstance(last_error, genai_errors.APIError) and last_error.code == 429:
            raise LLMError("The AI service's usage limit has been reached. Please try again later.")
        raise LLMError("The AI model is unavailable right now. Please try again in a moment.")
