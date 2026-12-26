"""Developer specialist for bounded workspace-based coding tasks.

This agent can inspect and edit files in the authenticated user's AgentForge
workspace. It does not execute shell commands, run tests, access the host
repository, or bypass workspace and permission controls.
"""
from ..agent_builder import AgentBuilder


def create():
    return AgentBuilder().create_agent(
        name="Developer Agent",
        role="Software Developer",
        description=(
            "Assists with code understanding, debugging, refactoring and "
            "implementation by reading and writing files in the authenticated "
            "user's isolated AgentForge workspace. When the container execution "
            "tool is available, it may run approved Python test and compile "
            "commands inside the isolated workspace container. It must report "
            "actual command results and never claim unperformed validation."
        ),
        capabilities=[
            "developer",
            "code_analysis",
            "debugging",
            "code_implementation",
            "refactoring",
            "test_authoring",
        ],
        metadata={
            "built_in": True,
            "workspace_only": True,
            "shell_execution_enabled": False,
            "container_execution_supported": True,
            "test_execution_enabled": True,
            "host_repository_access": False,
        },
        allowed_tools=("file_reader", "file_writer", "document_reader", "code_executor"),
        required_permissions=("filesystem_access", "code_execution"),
        input_contract={"required": ["goal"], "type": "task"},
        output_contract={
            "required": ["result", "files_inspected", "files_changed", "validation_limitations"],
            "type": "developer_task",
        },
    )
