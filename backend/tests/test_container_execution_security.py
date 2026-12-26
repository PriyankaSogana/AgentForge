import os
from pathlib import Path
from unittest.mock import patch

import pytest

from core.security.container_executor import (
    ContainerExecutionError,
    ContainerExecutionService,
)


def test_command_requires_argument_array_and_python_module():
    assert ContainerExecutionService.validate_command(["python", "-m", "pytest", "-q"]) == [
        "python", "-m", "pytest", "-q"
    ]
    with pytest.raises(ContainerExecutionError):
        ContainerExecutionService.validate_command("python -m pytest")
    with pytest.raises(ContainerExecutionError):
        ContainerExecutionService.validate_command(["bash", "-c", "id"])
    with pytest.raises(ContainerExecutionError):
        ContainerExecutionService.validate_command(["python", "-c", "print(1)"])
    with pytest.raises(ContainerExecutionError):
        ContainerExecutionService.validate_command(["python", "-m", "pip", "install", "x"])


def test_command_rejects_absolute_workspace_paths():
    with pytest.raises(ContainerExecutionError):
        ContainerExecutionService.validate_command(
            ["python", "-m", "pytest", "/etc/passwd"]
        )


def test_configuration_fails_closed_when_disabled():
    with patch("core.security.container_executor.settings") as settings:
        settings.CONTAINER_EXECUTION_ENABLED = False
        with pytest.raises(ContainerExecutionError, match="disabled"):
            ContainerExecutionService.validate_configuration()


def test_configuration_requires_pinned_digest():
    with patch("core.security.container_executor.settings") as settings:
        settings.CONTAINER_EXECUTION_ENABLED = True
        settings.CONTAINER_EXECUTION_IMAGE = "python:3.12-slim"
        with pytest.raises(ContainerExecutionError, match="immutable"):
            ContainerExecutionService.validate_configuration()


def test_docker_args_enforce_isolation_flags():
    service = ContainerExecutionService()
    workspace = Path("/tmp/agentforge-user-workspace")
    with patch.object(service, "validate_configuration", return_value="agentforge-python@sha256:" + "a" * 64):
        with patch("core.security.container_executor.settings") as settings:
            settings.CONTAINER_RUNTIME_BINARY = "docker"
            settings.CONTAINER_EXECUTION_PIDS_LIMIT = 64
            settings.CONTAINER_EXECUTION_MEMORY = "512m"
            settings.CONTAINER_EXECUTION_CPUS = "1"
            args = service.build_docker_args(
                workspace, ["python", "-m", "pytest", "-q"], "agentforge-test"
            )
    for flag in ("--pull", "never", "--network", "none", "--read-only", "--cap-drop", "ALL",
                 "--security-opt", "no-new-privileges:true", "--pids-limit",
                 "--memory", "--cpus", "--user", "--tmpfs", "--mount"):
        assert flag in args
    assert "agentforge-python@sha256:" + "a" * 64 in args
    assert "/workspace" in args
