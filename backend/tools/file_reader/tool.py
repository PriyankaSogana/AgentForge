from core.base.base_tool import BaseTool
from core.security.workspace import (
    WorkspaceAccessDenied,
    WorkspaceError,
    WorkspaceService,
)
from core.tools.tool_result import ToolResult


class FileReaderTool(BaseTool):
    def __init__(self, workspace_service=None):
        self.workspace_service = workspace_service or WorkspaceService()

    @property
    def name(self):
        return "file_reader"

    @property
    def category(self):
        return "filesystem"

    @property
    def description(self):
        return (
            "Reads UTF-8 text files from the authenticated user's "
            "AgentForge workspace."
        )

    @property
    def capabilities(self):
        return ["read workspace file", "load text document", "read user file"]

    @property
    def input_schema(self):
        return {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
            },
            "required": ["path"],
            "additionalProperties": False,
        }

    async def execute(self, context, **kwargs):
        path = kwargs.get("path")
        user_id = getattr(context, "user_id", None)

        if not user_id:
            return ToolResult(
                success=False,
                tool_name=self.name,
                error="Authenticated user identity is required",
            )

        if not isinstance(path, str) or not path.strip():
            return ToolResult(
                success=False,
                tool_name=self.name,
                error="A workspace-relative file path is required",
            )

        try:
            content = self.workspace_service.read_text(user_id, path)

            return ToolResult(
                success=True,
                tool_name=self.name,
                input={"path": path},
                output={"content": content, "path": path},
            )

        except WorkspaceAccessDenied:
            return ToolResult(
                success=False,
                tool_name=self.name,
                input={"path": path},
                error="File access denied by workspace security policy",
            )
        except WorkspaceError:
            return ToolResult(
                success=False,
                tool_name=self.name,
                input={"path": path},
                error="Workspace file operation failed",
            )
        except (OSError, UnicodeError):
            return ToolResult(
                success=False,
                tool_name=self.name,
                input={"path": path},
                error="Unable to read the requested workspace file",
            )

    async def health_check(self):
        return {
            "healthy": True,
            "message": "File Reader workspace integration initialized",
        }
