"""Google Gemini client with retries and model fallback.

Every LLM call in RelayMind goes through :class:`GeminiClient.generate`, which:

1. Tries the primary model, retrying transient failures (rate limits, 5xx,
   timeouts) with exponential backoff.
2. Falls back to the secondary model if the primary keeps failing.
3. Raises a single :class:`LLMError` with a human-readable message if both
   fail, so API endpoints can return a clean error instead of a traceback.
"""

from __future__ import annotations

import logging
import time

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

# HTTP status codes worth retrying (rate limit + transient server errors).
_RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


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

        for model in self.models:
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

        raise LLMError(f"The AI model is unavailable right now. Last error: {last_error}")
