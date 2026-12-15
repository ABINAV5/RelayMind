"""OpenAI client with retries, model fallback and quota awareness.

Every LLM call in RelayMind goes through :class:`OpenAIClient.generate`, which:

1. Tries the primary model, retrying transient failures (rate limits, 5xx,
   timeouts, network errors) with exponential backoff.
2. Falls back to the secondary model if the primary keeps failing.
3. Raises a single :class:`LLMError` with a human-readable message if both
   fail, so API endpoints return a clean error instead of a traceback.

Edge cases handled:
- **Quota exhausted** (HTTP 429 ``insufficient_quota``: billing/credits): retrying
  is pointless, so the model is put on a cool-down and skipped by every call.
- **Models that reject ``temperature``** (some reasoning models only accept the
  default): the call is repeated without it, and that model is remembered.

Note: embeddings are NOT done here. Hindsight creates and searches its own
embeddings; this client is only used by our agents to reason and write.
"""

from __future__ import annotations

import logging
import time

import openai
from openai import OpenAI

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

_RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504}
_QUOTA_COOLDOWN = 3600.0

# Shared by all clients in the process.
_cooldown_until: dict[str, float] = {}
_no_temperature: set[str] = set()


class LLMError(RuntimeError):
    """Raised when no model could produce a response."""


def _is_quota_exhausted(exc: Exception) -> bool:
    """True for 'out of credits / quota' errors, which retrying can't fix."""
    if not isinstance(exc, openai.RateLimitError):
        return False
    body = exc.body if isinstance(exc.body, dict) else {}
    code = body.get("code") or (body.get("error") or {}).get("code")
    return code == "insufficient_quota" or "insufficient_quota" in str(exc)


def _status(exc: Exception) -> int | None:
    return exc.status_code if isinstance(exc, openai.APIStatusError) else None


class OpenAIClient:
    """Thin wrapper around the OpenAI SDK with retry + fallback."""

    def __init__(
        self,
        settings: Settings | None = None,
        max_retries: int = 3,
        base_delay: float = 1.0,
        timeout: float = 60.0,
    ) -> None:
        self.settings = settings or get_settings()
        self.models = [self.settings.openai_primary_model, self.settings.openai_fallback_model]
        self.max_retries = max_retries
        self.base_delay = base_delay
        # The SDK's own retries are disabled: this class decides retry vs fallback.
        self._client = OpenAI(api_key=self.settings.openai_api_key, timeout=timeout, max_retries=0)

    def ping(self) -> None:
        """Cheap reachability check (model lookup, no tokens used).

        Raises:
            LLMError: If the key is invalid or the primary model doesn't exist.
        """
        try:
            self._client.models.retrieve(self.models[0])
        except Exception as exc:
            raise LLMError(f"OpenAI unreachable: {exc}") from exc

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
            temperature: Sampling temperature (low = factual). Ignored by models
                that don't support it.
            json_output: If True, force a JSON object response.

        Returns:
            The model's text response.

        Raises:
            LLMError: If every model and retry failed.
        """
        messages = ([{"role": "system", "content": system}] if system else []) + [
            {"role": "user", "content": prompt}
        ]
        now = time.monotonic()
        available = [m for m in self.models if _cooldown_until.get(m, 0.0) <= now] or self.models
        last_error: Exception | None = None

        for model in available:
            for attempt in range(1, self.max_retries + 1):
                try:
                    return self._call(model, messages, temperature, json_output)
                except openai.BadRequestError as exc:
                    if "temperature" in str(exc).lower() and model not in _no_temperature:
                        _no_temperature.add(model)  # retry at once without it
                        logger.info("OpenAI %s doesn't accept temperature; retrying without", model)
                        continue
                    last_error = exc
                    logger.warning("OpenAI %s rejected the request: %s", model, exc)
                    break  # bad request won't fix itself: try the fallback
                except Exception as exc:
                    last_error = exc
                    if _is_quota_exhausted(exc):
                        _cooldown_until[model] = time.monotonic() + _QUOTA_COOLDOWN
                        logger.warning("OpenAI %s quota exhausted, skipping it for 1h", model)
                        break
                    status = _status(exc)
                    if status is not None and status not in _RETRYABLE_STATUS:
                        logger.warning("OpenAI %s failed (%s): %s", model, status, exc)
                        break  # auth / unknown model: move to the fallback
                    logger.warning("OpenAI %s attempt %d failed (%s), retrying",
                                   model, attempt, status or type(exc).__name__)

                if attempt < self.max_retries:
                    time.sleep(self.base_delay * 2 ** (attempt - 1))

            logger.warning("Falling back from model %s", model)

        if last_error is not None and (_is_quota_exhausted(last_error) or _status(last_error) == 429):
            raise LLMError("The AI service's usage limit has been reached. Please try again later.")
        if isinstance(last_error, openai.AuthenticationError):
            raise LLMError("The AI service rejected the API key. Check OPENAI_API_KEY in .env.")
        raise LLMError("The AI model is unavailable right now. Please try again in a moment.")

    def _call(self, model: str, messages: list[dict], temperature: float, json_output: bool) -> str:
        kwargs: dict = {"model": model, "messages": messages}
        if model not in _no_temperature:
            kwargs["temperature"] = temperature
        if json_output:
            kwargs["response_format"] = {"type": "json_object"}
        response = self._client.chat.completions.create(**kwargs)
        text = (response.choices[0].message.content or "").strip()
        if not text:
            raise LLMError(f"{model} returned an empty response")
        return text
