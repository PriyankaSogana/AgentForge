
"""
AgentForge AI Tool Selection Engine.

Converts provider output into validated single-tool or multi-tool
decisions. Tool execution authorization and input validation remain
the responsibility of ToolExecutor.
"""

import json
import logging

from core.registry.tool_decision import ToolDecision
from core.registry.multi_tool_decision import (
    MultiToolDecision,
    SelectedTool,
)


logger = logging.getLogger(__name__)


class ToolSelector:
    """Uses AI reasoning to select available tools."""

    def __init__(self, provider=None):
        self.provider = provider

    async def select(self, task_description, tool_metadata):
        """Ask the configured provider to select the required tools."""

        if not self.provider:
            return ToolDecision(reason="No provider available")

        if not isinstance(task_description, str) or not task_description.strip():
            return ToolDecision(reason="Task description is empty")

        if not isinstance(tool_metadata, list):
            return ToolDecision(reason="Tool metadata is invalid")

        available_tools = {
            item.get("name")
            for item in tool_metadata
            if isinstance(item, dict)
            and isinstance(item.get("name"), str)
            and item.get("name")
        }

        if not available_tools:
            return ToolDecision(reason="No tools are available")

        prompt = f"""
You are a strict AI tool router.

Your only job is to map the user task to one or more available tools.
You must not answer the user.

User Task:
{task_description}

Available Tools:
{json.dumps(tool_metadata, indent=2)}

Instructions:
- Select the minimum number of tools required.
- Use only tools listed above.
- Never invent tool names.
- Never select a tool that is not listed.
- Supply all required arguments using the tool's input schema.
- Do not invent file paths or claim that files exist.
- If no tool is appropriate, return use_tool=false.
- Return JSON only.

Single Tool Format:
{{
  "use_tool": true,
  "tool_name": "calculator",
  "arguments": {{}},
  "reason": "Reason for selection"
}}

No Tool Format:
{{
  "use_tool": false,
  "reason": "No suitable tool is available"
}}

Multi Tool Format:
{{
  "tools": [
    {{
      "tool_name": "document_reader",
      "arguments": {{
        "path": "uploads/report.txt"
      }}
    }}
  ],
  "reason": "Reason for selecting multiple tools"
}}

Do not select network tools unless they are explicitly present
in the available tools list.
"""

        try:
            response = await self.provider.generate(prompt, None)
            return self.parse_response(
                response,
                available_tools=available_tools,
            )
        except Exception:
            logger.exception("AI tool selection failed")
            return ToolDecision(reason="Tool selection failed")

    def parse_response(self, response, available_tools=None):
        """
        Convert provider output into a validated decision.

        available_tools is optional for backward compatibility.
        When provided, every selected tool must exist in that set.
        """

        try:
            data = self._decode_response(response)

            if not isinstance(data, dict):
                return ToolDecision(reason="Invalid AI tool decision format")

            if "tools" in data:
                return self._parse_multi_tool_decision(
                    data,
                    available_tools,
                )

            return self._parse_single_tool_decision(
                data,
                available_tools,
            )

        except (TypeError, ValueError, json.JSONDecodeError):
            logger.warning("Provider returned malformed tool-selection JSON")
            return ToolDecision(reason="Invalid AI tool decision format")
        except Exception:
            logger.exception("Unable to parse AI tool decision")
            return ToolDecision(reason="Unable to parse tool decision")

    @staticmethod
    def _decode_response(response):
        """Decode supported provider response representations."""

        if isinstance(response, dict):
            return response

        if isinstance(response, str):
            content = response.strip()
        else:
            content = getattr(response, "content", None)

            if not isinstance(content, str):
                raise TypeError("Provider response has no text content")

            content = content.strip()

        if content.startswith("```"):
            lines = content.splitlines()

            if lines and lines[0].strip().lower() in (
                "```",
                "```json",
            ):
                lines = lines[1:]

            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]

            content = "\n".join(lines).strip()

        return json.loads(content)

    def _parse_single_tool_decision(self, data, available_tools):
        """Parse and validate a single-tool decision."""

        use_tool = data.get("use_tool", True)

        if not isinstance(use_tool, bool):
            return ToolDecision(reason="Invalid use_tool value")

        if not use_tool:
            return ToolDecision(
                reason=self._safe_reason(data.get("reason")),
            )

        tool_name = data.get("tool_name")
        arguments = data.get("arguments", {})

        if not self._valid_tool_name(tool_name):
            return ToolDecision(reason="Invalid tool name")

        if not isinstance(arguments, dict):
            return ToolDecision(reason="Tool arguments must be an object")

        if not self._is_available(tool_name, available_tools):
            return ToolDecision(reason="Selected tool is not available")

        confidence = data.get("confidence", 0.0)

        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
        ):
            return ToolDecision(reason="Invalid confidence value")

        return ToolDecision(
            tool_name=tool_name,
            arguments=arguments,
            reason=self._safe_reason(data.get("reason")),
            confidence=float(confidence),
        )

    def _parse_multi_tool_decision(self, data, available_tools):
        """Parse and validate a multi-tool decision."""

        selected = data.get("tools")

        if not isinstance(selected, list) or not selected:
            return ToolDecision(reason="Multi-tool selection is empty or invalid")

        parsed_tools = []
        seen_names = set()

        for item in selected:
            if not isinstance(item, dict):
                return ToolDecision(reason="Invalid multi-tool entry")

            tool_name = item.get("tool_name")
            arguments = item.get("arguments", {})

            if not self._valid_tool_name(tool_name):
                return ToolDecision(reason="Invalid tool name in multi-tool selection")

            if not isinstance(arguments, dict):
                return ToolDecision(reason="Tool arguments must be an object")

            if not self._is_available(tool_name, available_tools):
                return ToolDecision(reason="Selected tool is not available")

            if tool_name in seen_names:
                return ToolDecision(reason="Duplicate tool in multi-tool selection")

            seen_names.add(tool_name)

            parsed_tools.append(
                SelectedTool(
                    tool_name=tool_name,
                    arguments=arguments,
                )
            )

        return MultiToolDecision(
            tools=parsed_tools,
            reason=self._safe_reason(data.get("reason")),
        )

    @staticmethod
    def _valid_tool_name(value):
        return (
            isinstance(value, str)
            and bool(value.strip())
        )

    @staticmethod
    def _is_available(tool_name, available_tools):
        if available_tools is None:
            return True

        return tool_name in available_tools

    @staticmethod
    def _safe_reason(value):
        return value if isinstance(value, str) else ""
