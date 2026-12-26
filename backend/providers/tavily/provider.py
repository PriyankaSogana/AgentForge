
"""Tavily web search provider using AgentForge secure HTTP infrastructure."""

import json
import logging
import math
import ipaddress
from typing import Any
from urllib.parse import urlsplit

from config.settings import settings
from core.security.outbound_http import OutboundRequestDenied
from core.security.secure_http_client import SecureHTTPClient

logger = logging.getLogger(__name__)


class TavilyProviderError(Exception):
    """Safe Tavily provider error."""


class TavilySearchProvider:
    ENDPOINT = "https://api.tavily.com/search"

    ALLOWED_DEPTHS = frozenset({
        "basic",
        "advanced",
        "fast",
        "ultra-fast",
    })

    def __init__(
        self,
        api_key: str | None = None,
        search_depth: str | None = None,
        max_results: int | None = None,
        timeout_seconds: int | None = None,
        http_client: SecureHTTPClient | None = None,
    ):
        self.api_key = api_key if api_key is not None else settings.TAVILY_API_KEY
        self.search_depth = (
            search_depth
            if search_depth is not None
            else settings.TAVILY_SEARCH_DEPTH
        )
        self.max_results = (
            max_results
            if max_results is not None
            else settings.TAVILY_MAX_RESULTS
        )
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.TAVILY_TIMEOUT_SECONDS
        )

        if self.search_depth not in self.ALLOWED_DEPTHS:
            raise ValueError("Unsupported Tavily search depth")

        if (
            isinstance(self.max_results, bool)
            or not isinstance(self.max_results, int)
            or not 1 <= self.max_results <= 20
        ):
            raise ValueError("Tavily max_results must be between 1 and 20")

        if (
            isinstance(self.timeout_seconds, bool)
            or not isinstance(self.timeout_seconds, int)
            or not 1 <= self.timeout_seconds <= 60
        ):
            raise ValueError("Tavily timeout must be between 1 and 60 seconds")

        self.http_client = http_client or SecureHTTPClient(
            timeout_seconds=self.timeout_seconds,
        )

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    async def search(self, query: str) -> dict[str, Any]:
        """Execute a genuine Tavily web search."""

        if not self.configured:
            raise TavilyProviderError(
                "Web search provider is not configured"
            )

        if not isinstance(query, str):
            raise TavilyProviderError("Search query must be text")

        query = query.strip()

        if not query:
            raise TavilyProviderError("Search query cannot be empty")

        if len(query) > 400:
            raise TavilyProviderError(
                "Search query exceeds the 400-character limit"
            )

        payload = {
            "query": query,
            "search_depth": self.search_depth,
            "max_results": self.max_results,
            "include_answer": True,
            "include_raw_content": False,
        }

        try:
            response = await self.http_client.post_json(
                self.ENDPOINT,
                payload,
                authorization=f"Bearer {self.api_key}",
                max_request_bytes=16 * 1024,
            )

        except OutboundRequestDenied:
            logger.warning("Tavily outbound request denied")
            raise TavilyProviderError(
                "Web search request was denied by network security policy"
            ) from None

        except Exception:
            logger.exception("Tavily request failed")
            raise TavilyProviderError(
                "Web search provider request failed"
            ) from None

        status_code = response.get("status_code")

        if not isinstance(status_code, int):
            raise TavilyProviderError(
                "Invalid response from web search provider"
            )

        if status_code == 401 or status_code == 403:
            logger.error("Tavily authentication or authorization failed")
            raise TavilyProviderError(
                "Web search provider authentication failed"
            )

        if status_code == 429:
            raise TavilyProviderError(
                "Web search provider rate limit exceeded"
            )

        if status_code < 200 or status_code >= 300:
            logger.warning(
                "Tavily returned unsuccessful HTTP status: %s",
                status_code,
            )
            raise TavilyProviderError(
                "Web search provider returned an unsuccessful response"
            )

        try:
            data = json.loads(response.get("body", ""))
        except (TypeError, ValueError):
            raise TavilyProviderError(
                "Web search provider returned invalid JSON"
            ) from None

        return self._normalize_response(data)

    @staticmethod
    def _is_valid_source_url(value: str) -> bool:
        """Validate a citation URL without fetching it.

        Search results are untrusted data. This validates URL structure only;
        it deliberately does not visit result URLs or follow redirects.
        """
        if not isinstance(value, str) or not value or len(value) > 2048:
            return False
        if any(character.isspace() or ord(character) < 32 for character in value):
            return False
        try:
            parsed = urlsplit(value)
            hostname = parsed.hostname
            port = parsed.port
        except ValueError:
            return False
        if parsed.scheme.lower() not in {"http", "https"} or not hostname:
            return False
        if parsed.username is not None or parsed.password is not None:
            return False
        if parsed.fragment:
            return False
        if port is not None and port not in {80, 443}:
            return False
        hostname = hostname.rstrip(".").lower()
        if (
            hostname == "localhost"
            or hostname.endswith(".localhost")
            or hostname.endswith(".local")
        ):
            return False
        try:
            address = ipaddress.ip_address(hostname)
        except ValueError:
            address = None
        if address is not None and not address.is_global:
            return False
        return True

    @staticmethod
    def _normalize_response(data: Any) -> dict[str, Any]:
        """Validate and normalize the useful parts of a Tavily response."""
        if not isinstance(data, dict):
            raise TavilyProviderError(
                "Web search provider returned an invalid response structure"
            )
        raw_results = data.get("results")
        if not isinstance(raw_results, list):
            raise TavilyProviderError(
                "Web search provider returned an invalid results collection"
            )

        results = []
        for item in raw_results:
            if not isinstance(item, dict):
                continue
            title = item.get("title")
            url = item.get("url")
            content = item.get("content")
            score = item.get("score")
            if not all(
                isinstance(value, str) and value.strip()
                for value in (title, url, content)
            ):
                continue
            if not TavilySearchProvider._is_valid_source_url(url.strip()):
                continue

            if (
                isinstance(score, bool)
                or not isinstance(score, (int, float))
                or not math.isfinite(float(score))
                or not 0.0 <= float(score) <= 1.0
            ):
                score = None
            else:
                score = float(score)

            results.append({
                "title": title.strip()[:500],
                "url": url.strip()[:2048],
                "content": content.strip()[:5000],
                "score": score,
            })

        answer = data.get("answer")
        if not isinstance(answer, str):
            answer = None
        return {
            "answer": answer[:10000] if answer else None,
            "results": results,
            "result_count": len(results),
            "provider": "tavily",
        }

    async def health_check(self) -> dict[str, Any]:
        """Report configuration status without making an external request."""

        if not self.configured:
            return {
                "healthy": False,
                "status": "not_configured",
                "message": "Tavily API key is not configured",
            }

        return {
            "healthy": False,
            "status": "configured_unverified",
            "message": (
                "Tavily credentials are configured; provider reachability "
                "is verified only by a successful search request"
            ),
        }
