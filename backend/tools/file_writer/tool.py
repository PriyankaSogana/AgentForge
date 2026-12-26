from core.base.base_tool import BaseTool
from core.security.workspace import (
    WorkspaceAccessDenied,
    WorkspaceError,
    WorkspaceService,
)
from core.tools.tool_result import ToolResult


class FileWriterTool(BaseTool):
    def __init__(self, workspace_service=None):
        self.workspace_service = workspace_service or WorkspaceService()

    @property
    def name(self):
        return "file_writer"

    @property
    def category(self):
        return "filesystem"

    @property
    def description(self):
        return (
            "Creates or replaces a UTF-8 text file inside the "
            "authenticated user's AgentForge workspace."
        )

    @property
    def capabilities(self):
        return ["write workspace file", "save text document", "create user file"]

    @property
    def input_schema(self):
        return {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "content": {"type": "string"},
            },
            "required": ["path", "content"],
            "additionalProperties": False,
        }

    async def execute(self, context, **kwargs):
        path = kwargs.get("path")
        content = kwargs.get("content")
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
                error="A workspace-relative destination path is required",
            )

        if not isinstance(content, str):
            return ToolResult(
                success=False,
                tool_name=self.name,
                error="File content must be text",
            )

        try:
            result = self.workspace_service.write_text(
                user_id=user_id,
                relative_path=path,
                content=content,
            )

            return ToolResult(
                success=True,
                tool_name=self.name,
                input={"path": path},
                output=result,
            )

        except WorkspaceAccessDenied:
            return ToolResult(
                success=False,
                tool_name=self.name,
                input={"path": path},
                error="File write denied by workspace security policy",
            )
        except WorkspaceError:
            return ToolResult(
                success=False,
                tool_name=self.name,
                input={"path": path},
                error="Workspace file operation failed",
            )
        except OSError:
            return ToolResult(
                success=False,
                tool_name=self.name,
                input={"path": path},
                error="Unable to write the requested workspace file",
            )

    async def health_check(self):
        return {
            "healthy": True,
            "message": "File Writer workspace integration initialized",
        }
