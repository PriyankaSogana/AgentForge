"""Secure workspace document reader for text and structured-text formats."""
from pathlib import PurePosixPath

from core.base.base_tool import BaseTool
from core.security.workspace import (
    WorkspaceAccessDenied,
    WorkspaceError,
    WorkspaceService,
)
from core.tools.tool_result import ToolResult


class DocumentReaderTool(BaseTool):
    SUPPORTED_EXTENSIONS = {".txt", ".md", ".markdown", ".csv", ".json"}

    def __init__(self, workspace_service=None):
        self.workspace_service = workspace_service or WorkspaceService()

    @property
    def name(self):
        return "document_reader"

    @property
    def category(self):
        return "filesystem"

    @property
    def description(self):
        return (
            "Reads UTF-8 text, Markdown, CSV and JSON documents from the "
            "authenticated user's isolated AgentForge workspace."
        )

    @property
    def capabilities(self):
        return [
            "read document",
            "extract document text",
            "read markdown",
            "read csv document",
            "read json document",
            "summarize supplied document content",
        ]

    @property
    def input_schema(self):
        return {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "max_chars": {"type": "integer"},
            },
            "required": ["path"],
            "additionalProperties": False,
        }

    async def execute(self, context, **kwargs):
        path = kwargs.get("path")
        max_chars = kwargs.get("max_chars", 30000)
        user_id = getattr(context, "user_id", None)

        if not user_id:
            return ToolResult(False, self.name, error="Authenticated user identity is required")
        if not isinstance(path, str) or not path.strip():
            return ToolResult(False, self.name, error="A workspace-relative document path is required")
        if isinstance(max_chars, bool) or not isinstance(max_chars, int) or not 1 <= max_chars <= 100000:
            return ToolResult(False, self.name, error="max_chars must be an integer between 1 and 100000")

        extension = PurePosixPath(path).suffix.lower()
        if extension not in self.SUPPORTED_EXTENSIONS:
            return ToolResult(
                False, self.name, input={"path": path},
                error="Unsupported format. Supported formats: TXT, Markdown, CSV and JSON.",
                metadata={"supported_extensions": sorted(self.SUPPORTED_EXTENSIONS)},
            )

        try:
            content = self.workspace_service.read_text(user_id, path)
            if not isinstance(content, str):
                raise UnicodeError("Workspace returned non-text content")
            truncated = len(content) > max_chars
            excerpt = content[:max_chars]
            return ToolResult(
                True,
                self.name,
                input={"path": path, "max_chars": max_chars},
                output={
                    "path": path,
                    "format": extension.lstrip("."),
                    "content": excerpt,
                    "character_count": len(content),
                    "returned_character_count": len(excerpt),
                    "truncated": truncated,
                },
                metadata={"source": "authenticated_user_workspace"},
            )
        except WorkspaceAccessDenied:
            return ToolResult(False, self.name, input={"path": path},
                              error="Document access denied by workspace security policy")
        except WorkspaceError:
            return ToolResult(False, self.name, input={"path": path},
                              error="Workspace document operation failed")
        except (OSError, UnicodeError):
            return ToolResult(False, self.name, input={"path": path},
                              error="Unable to read the requested UTF-8 document")

    async def health_check(self):
        return {"healthy": True, "message": "Workspace document reader initialized"}
