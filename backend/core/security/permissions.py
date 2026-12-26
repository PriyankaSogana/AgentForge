
"""
Central permission definitions for AgentForge.

All non-public tool permissions are checked against the authenticated
user's database-backed permissions. Tools must fail closed when permission
validation is unavailable.
"""


class Permissions:
    """Permission identifiers used throughout the application."""

    EXECUTE_RUNTIME = "runtime.execute"
    VIEW_MISSION_CONTROL = "mission.view"
    MANAGE_WORKFLOWS = "workflow.manage"
    VIEW_MEMORY = "memory.view"
    MANAGE_TOOLS = "tools.manage"
    ADMIN = "admin"

    INTERNET_ACCESS = "internet_access"
    FILESYSTEM_ACCESS = "filesystem_access"
    DATABASE_ACCESS = "database_access"
    EMAIL_ACCESS = "email_access"
    GITHUB_ACCESS = "github_access"
    CODE_EXECUTION = "code_execution"


# Tools in this set do not require an additional database-backed tool
# permission. Authentication and runtime authorization still apply.
PUBLIC_TOOLS = {
    "calculator",
}


# Maps each protected tool to the permission required to execute it.
# ToolExecutor must deny execution if the permission service is missing,
# the user identity is unavailable, or permission verification fails.
TOOL_PERMISSION_REQUIREMENTS = {
    "file_reader": Permissions.FILESYSTEM_ACCESS,
    "file_writer": Permissions.FILESYSTEM_ACCESS,
    "document_reader": Permissions.FILESYSTEM_ACCESS,

    "data_analyzer": Permissions.FILESYSTEM_ACCESS,

    "http_client": Permissions.INTERNET_ACCESS,
    "web_search": Permissions.INTERNET_ACCESS,

    "code_executor": Permissions.CODE_EXECUTION,
}
