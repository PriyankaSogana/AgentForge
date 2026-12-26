"""Specialist tool for running approved Python checks in an isolated container."""
from core.base.base_tool import BaseTool
from core.security.container_executor import (
    ContainerExecutionError,
    ContainerExecutionService,
)
from core.tools.tool_result import ToolResult


class CodeExecutorTool(BaseTool):
    def __init__(self, execution_service=None):
        self.execution_service = execution_service or ContainerExecutionService()

    @property
    def name(self):
        return "code_executor"

    @property
    def category(self):
        return "developer"

    @property
    def description(self):
        return (
            "Runs approved Python test, compile or unittest module commands "
            "inside a no-network, resource-limited container with only the "
            "authenticated user's workspace mounted. Supply command as an "
            "argument array, never a shell string."
        )

    @property
    def capabilities(self):
        return ["run Python tests in isolated container", "compile Python workspace", "execute unittest suite"]

    @property
    def input_schema(self):
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 2,
                    "maxItems": 32,
                }
            },
            "required": ["command"],
            "additionalProperties": False,
        }

    async def execute(self, context, **kwargs):
        user_id = getattr(context, "user_id", None)
        if not user_id:
            return ToolResult(
                success=False, tool_name=self.name,
                error="Authenticated user identity is required",
            )
        try:
            result = await self.execution_service.execute(
                user_id=user_id,
                command=kwargs.get("command"),
            )
            return ToolResult(
                success=result["exit_code"] == 0,
                tool_name=self.name,
                input={"command": kwargs.get("command")},
                output=result,
                error="" if result["exit_code"] == 0 else "Command completed with a non-zero exit code",
                metadata={"exit_code": result["exit_code"], "container_isolated": True},
            )
        except ContainerExecutionError as exc:
            return ToolResult(
                success=False, tool_name=self.name,
                input={"command": kwargs.get("command")},
                error=str(exc),
                metadata={"container_isolated": False},
            )

    async def health_check(self):
        try:
            image = self.execution_service.validate_configuration()
            return {"healthy": True, "message": "Container execution is configured", "image": image}
        except ContainerExecutionError as exc:
            return {"healthy": False, "message": str(exc)}
