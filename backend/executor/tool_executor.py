
"""
Secure AgentForge Tool Executor.

Centralizes tool input validation, authorization,
timeouts, and execution result handling.
"""

import asyncio
import logging
import math
import time
from uuid import uuid4
from core.security.permissions import (
    PUBLIC_TOOLS,
    TOOL_PERMISSION_REQUIREMENTS,
)
from config.settings import settings
from core.tools.tool_result import ToolResult


logger = logging.getLogger(__name__)


# These tools remain disabled until their dedicated
# security and isolation boundaries are implemented.
RESTRICTED_TOOLS = frozenset({
    # Generic URL access and the retired legacy search tool remain blocked.
    # web_search is a fixed-endpoint Tavily adapter and still requires
    # INTERNET_ACCESS plus any specialist allowlist below.
    "http_client",
    "search",
})


class ToolExecutor:
    def __init__(
        self,
        tool_registry,
        timeout_seconds=None,
        permission_service=None,
    ):
        self.tool_registry = tool_registry
        self.permission_service = permission_service

        configured_timeout = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.DEFAULT_TIMEOUT_SECONDS
        )

        if (
            isinstance(configured_timeout, bool)
            or not isinstance(configured_timeout, (int, float))
            or not math.isfinite(configured_timeout)
            or configured_timeout <= 0
        ):
            raise ValueError(
                "Tool timeout must be a positive finite number"
            )

        self.timeout_seconds = float(configured_timeout)

    async def execute(self, tool_name, context, arguments=None):
        invocation_id = str(uuid4())
        start = time.perf_counter()

        user_id = getattr(context, "user_id", None)
        task_id = getattr(context, "task_id", None)
        execution_context_id = getattr(
            context, "execution_id", None
        )

        try:
            if not isinstance(tool_name, str) or not tool_name:
                return self._failure(
                    tool_name,
                    "Invalid tool name",
                    invocation_id,
                    user_id=user_id,
                    task_id=task_id,
                    execution_context_id=execution_context_id,
                )

            try:
                tool = self.tool_registry.get(tool_name)
            except KeyError:
                tool = None

            if tool is None:
                return self._failure(
                    tool_name,
                    "Tool is not registered",
                    invocation_id,
                    user_id=user_id,
                    task_id=task_id,
                    execution_context_id=execution_context_id,
                    policy_result="denied",
                )

            # Specialist allowlists are additional restrictions, never grants.
            # They are populated only by AgentExecutor from a registered
            # specialist definition and travel through trusted runtime metadata.
            context_metadata = getattr(context, "metadata", {}) or {}
            specialist_allowlist = context_metadata.get("agent_allowed_tools")
            if specialist_allowlist is not None:
                if (
                    not isinstance(specialist_allowlist, (list, tuple, set, frozenset))
                    or tool_name not in specialist_allowlist
                ):
                    return self._failure(
                        tool_name,
                        "Tool is not allowed for the active specialist",
                        invocation_id,
                        user_id=user_id,
                        task_id=task_id,
                        execution_context_id=execution_context_id,
                        policy_result="denied",
                    )

            authorized, authorization_error = await self._authorize_tool(
                tool_name,
                user_id,
            )

            if not authorized:
                logger.warning(
                    "Tool authorization denied: tool=%s user_id=%s",
                    tool_name,
                    user_id,
                )

                return self._failure(
                    tool_name,
                    authorization_error,
                    invocation_id,
                    user_id=user_id,
                    task_id=task_id,
                    execution_context_id=execution_context_id,
                    policy_result="denied",
                )

            # This deny policy is intentional. Authentication alone
            # does not make filesystem/network access safe.
            if tool_name in RESTRICTED_TOOLS:
                return self._failure(
                    tool_name,
                    "Tool execution is disabled pending "
                    "security isolation implementation",
                    invocation_id,
                    user_id=user_id,
                    task_id=task_id,
                    execution_context_id=execution_context_id,
                    policy_result="denied",
                )

            if arguments is None:
                arguments = {}

            if not isinstance(arguments, dict):
                return self._failure(
                    tool_name,
                    "Tool arguments must be an object",
                    invocation_id,
                    user_id=user_id,
                    task_id=task_id,
                    execution_context_id=execution_context_id,
                )

            # Copy model-generated arguments. Never mutate the
            # original decision object.
            arguments = dict(arguments)

            validation_error = self.validate_input(
                tool, arguments
            )

            if validation_error:
                return self._failure(
                    tool_name,
                    validation_error,
                    invocation_id,
                    user_id=user_id,
                    task_id=task_id,
                    execution_context_id=execution_context_id,
                )

            result = await asyncio.wait_for(
                tool.execute(context, **arguments),
                timeout=self.timeout_seconds,
            )

            elapsed = time.perf_counter() - start

            if not isinstance(result, ToolResult):
                return self._failure(
                    tool_name,
                    "Tool returned an invalid response type",
                    invocation_id,
                    elapsed,
                    user_id=user_id,
                    task_id=task_id,
                    execution_context_id=execution_context_id,
                )

            # Normalize optional fields before enriching the result.
            existing_metadata = (
                result.metadata
                if isinstance(result.metadata, dict)
                else {}
            )

            existing_logs = (
                result.logs
                if isinstance(result.logs, list)
                else []
            )

            result.metadata = {
                **existing_metadata,
                "invocation_id": invocation_id,
                "execution_id": execution_context_id,
                "tool_name": tool_name,
                "user_id": user_id,
                "task_id": task_id,
                "execution_context_id": execution_context_id,
                "policy_result": "allowed",
            }

            result.logs = list(existing_logs)
            result.execution_time = elapsed

            status = (
                "executed successfully"
                if result.success
                else "failed"
            )
            result.logs.append(f"{tool_name} {status}")

            return result

        except asyncio.TimeoutError:
            elapsed = time.perf_counter() - start

            logger.warning(
                "Tool execution timed out: tool=%s invocation_id=%s",
                tool_name,
                invocation_id,
            )

            return self._failure(
                tool_name,
                f"Tool execution timed out after "
                f"{self.timeout_seconds:g} seconds",
                invocation_id,
                elapsed,
                user_id=user_id,
                task_id=task_id,
                execution_context_id=execution_context_id,
            )

        except asyncio.CancelledError:
            # Preserve cancellation semantics. Do not convert
            # application shutdown or task cancellation into success.
            raise

        except Exception:
            elapsed = time.perf_counter() - start

            # Full traceback remains in server logs. Do not expose
            # exception text, credentials, paths or URLs to callers.
            logger.exception(
                "Tool execution failed: tool=%s invocation_id=%s",
                tool_name,
                invocation_id,
            )

            return self._failure(
                tool_name,
                "Tool execution failed due to an internal error",
                invocation_id,
                elapsed,
                user_id=user_id,
                task_id=task_id,
                execution_context_id=execution_context_id,
            )

    async def _authorize_tool(self, tool_name, user_id):
        """
        Check user-specific permission before tool execution.

        Permission checks use only the trusted execution context.
        Missing services, missing identities and database failures
        must never grant access.
        """
        required_permission = TOOL_PERMISSION_REQUIREMENTS.get(tool_name)

        if required_permission is None:
            if tool_name in PUBLIC_TOOLS:
                return True, None

            logger.warning(
                "Tool denied because no authorization policy is configured: tool=%s",
                tool_name,
            )
            return False, "Tool is not authorized by the security policy"

        if not user_id:
            return False, "Authenticated user identity is required"

        if self.permission_service is None:
            return False, "Permission service is unavailable"

        try:
            granted = await self.permission_service.has_permission(
                user_id,
                required_permission,
            )
        except Exception:
            logger.exception(
                "Tool authorization failed: tool=%s",
                tool_name,
            )
            return False, "Permission verification failed"

        if not granted:
            return False, "Required permission has not been granted"

        return True, None

    @staticmethod
    def _failure(
        tool_name,
        error,
        invocation_id,
        elapsed=0.0,
        user_id=None,
        task_id=None,
        execution_context_id=None,
        policy_result="failed",
    ):
        return ToolResult(
            success=False,
            tool_name=tool_name or "unknown",
            error=error,
            execution_time=elapsed,
            metadata={
                "invocation_id": invocation_id,
                "execution_id": execution_context_id,
                "tool_name": tool_name,
                "user_id": user_id,
                "task_id": task_id,
                "execution_context_id": execution_context_id,
                "policy_result": policy_result,
            },
            logs=[
                f"{tool_name or 'unknown'} failed"
            ],
        )

    @staticmethod
    def validate_input(tool, arguments):
        if not isinstance(arguments, dict):
            return "Tool arguments must be an object"

        schema = getattr(tool, "input_schema", None) or {}

        if not isinstance(schema, dict):
            return "Tool input schema is invalid"

        # Backward-compatible descriptive schema:
        # {"expression": "Expression such as 800*0.25"}
        #
        # Formal JSON-style schema:
        # {
        #   "type": "object",
        #   "properties": {
        #       "expression": {"type": "string"}
        #   },
        #   "required": ["expression"],
        #   "additionalProperties": False
        # }

        if schema.get("type") == "object":
            properties = schema.get("properties", {})
            required = schema.get("required", [])

            if not isinstance(properties, dict):
                return "Tool input schema properties are invalid"

            if not isinstance(required, list):
                return "Tool input schema required fields are invalid"

            missing = [
                field for field in required
                if field not in arguments
            ]

            if missing:
                return (
                    "Invalid tool input: missing "
                    + ", ".join(missing)
                )

            additional_allowed = schema.get(
                "additionalProperties", False
            )

            unexpected = set(arguments) - set(properties)

            if unexpected and additional_allowed is False:
                return (
                    "Invalid tool input: unexpected fields "
                    + ", ".join(sorted(unexpected))
                )

            for field, value in arguments.items():
                definition = properties.get(field)

                if definition is None:
                    continue

                if not isinstance(definition, dict):
                    return (
                        f"Invalid schema definition for field: {field}"
                    )

                expected_type = definition.get("type")

                valid = ToolExecutor._matches_json_type(
                    value, expected_type
                )

                if not valid:
                    return (
                        f"Invalid type for field '{field}': "
                        f"expected {expected_type}"
                    )

            return None

        # Legacy descriptive schemas: every declared key is required.
        missing = [
            field for field in schema
            if field not in arguments
        ]

        if missing:
            return (
                "Invalid tool input: missing "
                + ", ".join(missing)
            )

        unexpected = set(arguments) - set(schema)

        if unexpected:
            return (
                "Invalid tool input: unexpected fields "
                + ", ".join(sorted(unexpected))
            )

        return None

    @staticmethod
    def _matches_json_type(value, expected_type):
        if expected_type is None:
            return True

        checks = {
            "string": lambda v: isinstance(v, str),
            "integer": lambda v: (
                isinstance(v, int) and not isinstance(v, bool)
            ),
            "number": lambda v: (
                isinstance(v, (int, float))
                and not isinstance(v, bool)
                and (
                    not isinstance(v, float)
                    or math.isfinite(v)
                )
            ),
            "boolean": lambda v: isinstance(v, bool),
            "object": lambda v: isinstance(v, dict),
            "array": lambda v: isinstance(v, list),
            "null": lambda v: v is None,
        }

        check = checks.get(expected_type)

        if check is None:
            return False

        return check(value)

    def validate_result(self, result):
        return isinstance(result, ToolResult)

    def missing_fields(self, tool, arguments):
        schema = getattr(tool, "input_schema", None) or {}

        if schema.get("type") == "object":
            required = schema.get("required", [])
        else:
            required = list(schema)

        return [
            field for field in required
            if field not in arguments
        ]
