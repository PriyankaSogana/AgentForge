"""Docker-backed, per-user code execution boundary.

User code is never executed on the AgentForge API host. This module invokes a
local Docker daemon to run a constrained container with only the authenticated
user's workspace mounted. Execution is disabled unless explicitly enabled with
an immutable image digest.
"""
from __future__ import annotations

import asyncio
import os
import re
import shutil
import uuid
from pathlib import Path
from typing import Sequence

from config.settings import settings
from core.security.workspace import WorkspaceService


class ContainerExecutionError(Exception):
    """Safe, expected container execution failure."""


class ContainerExecutionService:
    ALLOWED_MODULES = frozenset({"pytest", "compileall", "unittest"})
    IMAGE_DIGEST = re.compile(
        r"^[A-Za-z0-9._/:+-]+@sha256:[0-9a-f]{64}$"
    )

    def __init__(self, workspace_service: WorkspaceService | None = None):
        self.workspace_service = workspace_service or WorkspaceService()

    @classmethod
    def validate_configuration(cls) -> str:
        if not settings.CONTAINER_EXECUTION_ENABLED:
            raise ContainerExecutionError(
                "Container code execution is disabled"
            )

        image = str(settings.CONTAINER_EXECUTION_IMAGE or "").strip()
        if not cls.IMAGE_DIGEST.fullmatch(image):
            raise ContainerExecutionError(
                "Container execution requires an immutable image reference "
                "ending in @sha256:<64 hex characters>"
            )

        binary = str(settings.CONTAINER_RUNTIME_BINARY or "").strip()
        if not binary or shutil.which(binary) is None:
            raise ContainerExecutionError(
                "Configured container runtime is unavailable"
            )
        return image

    @classmethod
    def validate_command(cls, command: Sequence[str]) -> list[str]:
        if (
            not isinstance(command, (list, tuple))
            or not 3 <= len(command) <= 32
        ):
            raise ContainerExecutionError(
                "Command must be an argument array with 3 to 32 entries"
            )

        args: list[str] = []
        total = 0
        for item in command:
            if not isinstance(item, str) or not item or "\x00" in item:
                raise ContainerExecutionError(
                    "Command arguments must be non-empty strings"
                )
            if len(item) > 2048:
                raise ContainerExecutionError(
                    "A command argument exceeds the size limit"
                )
            total += len(item)
            args.append(item)

        if total > 8192:
            raise ContainerExecutionError(
                "Command exceeds the maximum argument size"
            )

        if args[0] not in {"python", "python3"}:
            raise ContainerExecutionError(
                "Only Python commands are permitted"
            )
        if args[1] != "-m" or args[2] not in cls.ALLOWED_MODULES:
            raise ContainerExecutionError(
                "Only python -m pytest, python -m compileall, and "
                "python -m unittest are permitted"
            )
        if any(arg.startswith("/") for arg in args[3:]):
            raise ContainerExecutionError(
                "Absolute paths are not permitted"
            )
        return args

    def build_docker_args(
        self,
        workspace: Path,
        command: Sequence[str],
        name: str,
    ) -> list[str]:
        image = self.validate_configuration()
        uid = os.getuid() if hasattr(os, "getuid") else 65534
        gid = os.getgid() if hasattr(os, "getgid") else 65534

        return [
            settings.CONTAINER_RUNTIME_BINARY,
            "run",
            "--rm",
            "--name", name,
            "--pull", "never",
            "--network", "none",
            "--read-only",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges:true",
            "--pids-limit", str(settings.CONTAINER_EXECUTION_PIDS_LIMIT),
            "--memory", str(settings.CONTAINER_EXECUTION_MEMORY),
            "--cpus", str(settings.CONTAINER_EXECUTION_CPUS),
            "--user", f"{uid}:{gid}",
            "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=64m",
            "--env", "HOME=/tmp",
            "--env", "PYTHONDONTWRITEBYTECODE=1",
            "--env", "PYTHONPYCACHEPREFIX=/tmp/pycache",
            "--mount", f"type=bind,src={workspace},dst=/workspace,rw",
            "--workdir", "/workspace",
            image,
            *command,
        ]

    async def _read_bounded(
        self,
        stream,
        limit: int,
    ) -> tuple[bytes, bool]:
        captured = bytearray()
        truncated = False

        while True:
            chunk = await stream.read(8192)
            if not chunk:
                break

            remaining = limit - len(captured)
            if remaining > 0:
                captured.extend(chunk[:remaining])
            if len(chunk) > max(remaining, 0):
                truncated = True

        return bytes(captured), truncated

    async def _cleanup_container(self, name: str) -> None:
        binary = settings.CONTAINER_RUNTIME_BINARY
        for args in (
            [binary, "kill", name],
            [binary, "rm", "-f", name],
        ):
            try:
                proc = await asyncio.create_subprocess_exec(
                    *args,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                await asyncio.wait_for(proc.wait(), timeout=5)
            except (OSError, asyncio.TimeoutError):
                pass

    async def execute(
        self,
        user_id: str,
        command: Sequence[str],
    ) -> dict:
        safe_command = self.validate_command(command)
        self.validate_configuration()

        if not user_id:
            raise ContainerExecutionError(
                "Authenticated user identity is required"
            )

        try:
            workspace_value = (
                self.workspace_service.initialize_user_workspace(user_id)
            )
            workspace = Path(workspace_value).resolve(strict=True)
        except Exception:
            raise ContainerExecutionError(
                "User workspace is unavailable"
            ) from None

        if not workspace.is_dir():
            raise ContainerExecutionError(
                "User workspace is unavailable"
            )

        name = "agentforge-" + uuid.uuid4().hex[:24]
        docker_args = self.build_docker_args(
            workspace,
            safe_command,
            name,
        )

        try:
            process = await asyncio.create_subprocess_exec(
                *docker_args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                start_new_session=True,
            )
        except OSError:
            raise ContainerExecutionError(
                "Unable to start the container runtime"
            ) from None

        output_limit = settings.CONTAINER_EXECUTION_OUTPUT_LIMIT_BYTES
        stdout_task = asyncio.create_task(
            self._read_bounded(process.stdout, output_limit)
        )
        stderr_task = asyncio.create_task(
            self._read_bounded(process.stderr, output_limit)
        )
        wait_task = asyncio.create_task(process.wait())

        try:
            try:
                (stdout_data, stdout_truncated), (
                    stderr_data,
                    stderr_truncated,
                ), exit_code = await asyncio.wait_for(
                    asyncio.gather(
                        stdout_task,
                        stderr_task,
                        wait_task,
                    ),
                    timeout=settings.CONTAINER_EXECUTION_TIMEOUT_SECONDS,
                )
            except asyncio.TimeoutError:
                await self._cleanup_container(name)
                raise ContainerExecutionError(
                    "Container execution timed out"
                ) from None
            except asyncio.CancelledError:
                await self._cleanup_container(name)
                raise

            return {
                "exit_code": int(exit_code),
                "stdout": stdout_data.decode(
                    "utf-8",
                    errors="replace",
                ),
                "stderr": stderr_data.decode(
                    "utf-8",
                    errors="replace",
                ),
                "timed_out": False,
                "output_truncated": (
                    stdout_truncated or stderr_truncated
                ),
            }
        finally:
            if process.returncode is None:
                await self._cleanup_container(name)
            for task in (stdout_task, stderr_task, wait_task):
                if not task.done():
                    task.cancel()
