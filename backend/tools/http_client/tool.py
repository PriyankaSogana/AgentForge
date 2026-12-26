
"""Secure outbound HTTP GET tool."""

import logging

from core.base.base_tool import BaseTool
from core.base.base_types import ExecutionContext
from core.tools.tool_result import ToolResult
from core.security.outbound_http import OutboundRequestDenied
from core.security.secure_http_client import SecureHTTPClient


logger = logging.getLogger(__name__)


class HttpClientTool(BaseTool):

    @property
    def name(self) -> str:
        return "http_client"

    @property
    def category(self) -> str:
        return "network"

    @property
    def description(self) -> str:
        return (
            "Fetches a public HTTP or HTTPS URL using restricted "
            "outbound networking. Only GET requests are supported."
        )

    @property
    def capabilities(self) -> list[str]:
        return [
            "http get",
            "fetch public url",
            "retrieve public api response",
        ]

    @property
    def input_schema(self) -> dict:
        # Preserve the legacy schema format currently used by ToolExecutor.
        return {
            "url": "Public HTTP or HTTPS URL to fetch"
        }

    async def execute(
        self,
        context: ExecutionContext,
        **kwargs,
    ) -> ToolResult:

        url = kwargs.get("url")

        if not isinstance(url, str) or not url.strip():
            return ToolResult(
                success=False,
                tool_name=self.name,
                error="A valid URL is required",
            )

        try:
            client = SecureHTTPClient()
            result = await client.get(url.strip())

            return ToolResult(
                success=True,
                tool_name=self.name,
                input={
                    "url_provided": True,
                },
                output=result,
                metadata={
                    "execution_id": context.execution_id,
                    "network_policy": "validated_and_ip_pinned",
                },
            )

        except OutboundRequestDenied as error:
            return ToolResult(
                success=False,
                tool_name=self.name,
                input={
                    "url_provided": True,
                },
                error=str(error),
                metadata={
                    "execution_id": context.execution_id,
                    "network_policy": "denied",
                },
            )

        except Exception:
            # Keep detailed diagnostics server-side only.
            logger.exception(
                "Unexpected HTTP tool failure; execution_id=%s",
                context.execution_id,
            )

            return ToolResult(
                success=False,
                tool_name=self.name,
                input={
                    "url_provided": True,
                },
                error="Outbound HTTP request failed",
                metadata={
                    "execution_id": context.execution_id,
                },
            )

    async def health_check(self) -> dict:
        return {
            "healthy": True,
            "message": (
                "Secure HTTP client initialized; "
                "execution remains subject to network security policy"
            ),
        }
