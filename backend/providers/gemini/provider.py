
"""
Google Gemini provider using the official Google Gen AI SDK.

Uses native asynchronous SDK operations, bounded retries,
execution timeouts, and cached model health checks.
"""

import asyncio
import logging
import random
import time
from typing import Any

from google import genai
from google.genai import types

from config.settings import settings
from core.base.base_provider import BaseProvider
from core.base.base_types import ExecutionContext
from core.providers import ProviderConfig, ProviderResponse
from core.providers.provider_types import ProviderHealth

logger = logging.getLogger(__name__)

RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}


class GeminiProvider(BaseProvider):
    def __init__(self, config: ProviderConfig):
        self.config = config
        self._health_cache: tuple[float, ProviderHealth] | None = None
        self._client = None

        if config.api_key:
            self._client = genai.Client(api_key=config.api_key)

    @property
    def name(self) -> str:
        return "gemini"

    async def generate(
        self,
        prompt: str,
        context: ExecutionContext,
    ) -> ProviderResponse:

        if self._client is None:
            raise RuntimeError(
                "Gemini is not configured: "
                "GEMINI_API_KEY is not set"
            )

        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Prompt must be a non-empty string")

        generation_config = types.GenerateContentConfig(
            temperature=float(
                self.config.extra_params.get(
                    "temperature",
                    settings.GEMINI_TEMPERATURE,
                )
            ),
            max_output_tokens=int(
                self.config.extra_params.get(
                    "max_output_tokens",
                    settings.GEMINI_MAX_OUTPUT_TOKENS,
                )
            ),
        )

        max_retries = max(0, settings.PROVIDER_MAX_RETRIES)

        for attempt in range(max_retries + 1):
            try:
                response = await asyncio.wait_for(
                    self._client.aio.models.generate_content(
                        model=self.config.model,
                        contents=prompt,
                        config=generation_config,
                    ),
                    timeout=settings.PROVIDER_GENERATION_TIMEOUT_SECONDS,
                )

                response_text = response.text

                if not response_text or not response_text.strip():
                    raise RuntimeError(
                        "Gemini returned no text. "
                        "The response may have been blocked, "
                        "empty, or contain non-text output."
                    )

                self._health_cache = None

                usage = getattr(response, "usage_metadata", None)

                metadata = {}

                if usage is not None:
                    metadata = {
                        "prompt_token_count": getattr(
                            usage, "prompt_token_count", None
                        ),
                        "candidates_token_count": getattr(
                            usage, "candidates_token_count", None
                        ),
                        "total_token_count": getattr(
                            usage, "total_token_count", None
                        ),
                    }

                return ProviderResponse(
                    content=response_text,
                    provider=self.name,
                    model=self.config.model,
                    metadata=metadata,
                )

            except asyncio.TimeoutError:
                if attempt >= max_retries:
                    raise RuntimeError(
                        "Gemini generation timed out after "
                        f"{settings.PROVIDER_GENERATION_TIMEOUT_SECONDS} "
                        "seconds"
                    ) from None

                await self._retry_delay(attempt)

            except Exception as error:
                if not self._is_retryable(error) or attempt >= max_retries:
                    logger.error(
                        "Gemini generation failed: %s: %s",
                        type(error).__name__,
                        self._sanitize(str(error)),
                    )
                    raise RuntimeError(
                        "Gemini generation failed "
                        f"({type(error).__name__}): "
                        f"{self._sanitize(str(error))}"
                    ) from error

                await self._retry_delay(attempt)

        raise RuntimeError("Gemini generation failed unexpectedly")

    @staticmethod
    def _is_retryable(error: Exception) -> bool:
        status_code = getattr(error, "code", None)

        if status_code in RETRYABLE_STATUS_CODES:
            return True

        if isinstance(
            error,
            (ConnectionError, TimeoutError, asyncio.TimeoutError),
        ):
            return True

        return False

    @staticmethod
    async def _retry_delay(attempt: int) -> None:
        base = settings.PROVIDER_RETRY_BASE_DELAY_SECONDS
        delay = min(base * (2 ** attempt), 10.0)
        delay += random.uniform(0, delay * 0.2)
        await asyncio.sleep(delay)

    def _sanitize(self, message: str) -> str:
        key = self.config.api_key

        if key:
            message = message.replace(key, "***")

        return message[:300]

    async def health_check(self) -> ProviderHealth:
        if self._client is None:
            return ProviderHealth(
                name=self.name,
                healthy=False,
                message="GEMINI_API_KEY is not configured",
            )

        cached = self._health_cache

        if (
            cached is not None
            and time.monotonic() - cached[0]
            < settings.PROVIDER_HEALTH_TTL_SECONDS
        ):
            return cached[1]

        health = await self._probe()

        self._health_cache = (time.monotonic(), health)

        return health

    async def _probe(self) -> ProviderHealth:
        try:
            model_name = self.config.model

            if model_name.startswith("models/"):
                model_name = model_name.removeprefix("models/")

            await asyncio.wait_for(
                self._client.aio.models.get(model=model_name),
                timeout=settings.PROVIDER_HEALTH_TIMEOUT_SECONDS,
            )

            return ProviderHealth(
                name=self.name,
                healthy=True,
                message=(
                    f"Gemini reachable, model "
                    f"'{self.config.model}' found"
                ),
            )

        except asyncio.TimeoutError:
            return ProviderHealth(
                name=self.name,
                healthy=False,
                message="Gemini health probe timed out",
            )

        except Exception as error:
            detail = self._sanitize(str(error))

            logger.warning(
                "Gemini health probe failed: %s: %s",
                type(error).__name__,
                detail,
            )

            return ProviderHealth(
                name=self.name,
                healthy=False,
                message=(
                    f"Gemini health probe failed "
                    f"({type(error).__name__}): {detail}"
                ),
            )

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aio.aclose()
            self._client = None
