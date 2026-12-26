
"""Real Tavily-backed web search tool."""

import logging

from core.base.base_tool import BaseTool
from core.base.base_types import ExecutionContext
from core.tools.tool_result import ToolResult
from providers.tavily.provider import (
    TavilyProviderError,
    TavilySearchProvider,
)

logger = logging.getLogger(__name__)


class WebSearchTool(BaseTool):

    def __init__(self):
        self.provider = TavilySearchProvider()

    @property
    def name(self):
        return "web_search"

    @property
    def category(self):
        return "network"

    @property
    def description(self):
        return (
            "Searches the public web using Tavily and returns "
            "relevant sources, URLs, summaries and relevance scores."
        )

    @property
    def capabilities(self):
        return [
            "web search",
            "internet search",
            "research information",
            "find reliable sources",
            "retrieve relevant web pages",
        ]

    @property
    def input_schema(self):
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 400,
                    "description": "The information to search for.",
                },
            },
            "required": ["query"],
            "additionalProperties": False,
        }

    async def execute(
        self,
        context: ExecutionContext,
        **kwargs,
    ):
        query = kwargs.get("query")

        if not isinstance(query, str) or not query.strip():
            return ToolResult(
                success=False,
                tool_name=self.name,
                error="A valid search query is required",
            )


        if len(query.strip()) > 400:
            return ToolResult(
                success=False,
                tool_name=self.name,
                error="Search query must not exceed 400 characters",
            )

        try:
            output = await self.provider.search(query)

            return ToolResult(
                success=True,
                tool_name=self.name,
                input={"query": query.strip()},
                output=output,
                metadata={
                    "provider": "tavily",
                    "result_count": output["result_count"],
                },
            )

        except TavilyProviderError as exc:
            return ToolResult(
                success=False,
                tool_name=self.name,
                input={"query": query.strip()},
                error=str(exc),
                metadata={
                    "provider": "tavily",
                },
            )

        except Exception:
            logger.exception("Unexpected web search tool failure")

            return ToolResult(
                success=False,
                tool_name=self.name,
                error="Web search failed due to an internal error",
            )

    async def health_check(self):
        return await self.provider.health_check()
