
"""Descriptor-based, user-isolated workspace filesystem service.

Filesystem reads and writes are performed relative to trusted directory
descriptors. Symlink traversal is blocked using O_NOFOLLOW.
"""

import os
import stat
import secrets
from pathlib import Path
from uuid import UUID

from config.settings import settings


class WorkspaceError(Exception):
    """Base exception for workspace security failures."""


class WorkspaceAccessDenied(WorkspaceError):
    """Raised when workspace access violates security policy."""


class WorkspaceService:
    DIRECTORIES = ("uploads", "outputs", "temp")

    DIR_FLAGS = (
        os.O_RDONLY
        | os.O_DIRECTORY
        | os.O_NOFOLLOW
        | os.O_CLOEXEC
    )

    FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC

    def __init__(self, root=None):
        configured_root = (
            root if root is not None else settings.WORKSPACE_ROOT
        )

        # Keep the lexical absolute path. Do not resolve symlinks here.
        self.root = Path(os.path.abspath(
            os.path.expanduser(str(configured_root))
        ))

        if self.root == Path(self.root.anchor):
            raise ValueError("Workspace root cannot be a filesystem root")

        self.max_file_size_bytes = settings.WORKSPACE_MAX_FILE_SIZE_BYTES

        if self.max_file_size_bytes <= 0:
            raise ValueError("Workspace file size limit must be positive")

    @staticmethod
    def _normalize_user_id(user_id):
        if not user_id:
            raise WorkspaceAccessDenied(
                "Authenticated user identity is required"
            )

        try:
            return str(UUID(str(user_id)))
        except (ValueError, TypeError, AttributeError):
            raise WorkspaceAccessDenied(
                "Invalid authenticated user identity"
            ) from None

    def get_user_root(self, user_id):
        normalized_id = self._normalize_user_id(user_id)
        return self.root / normalized_id

    @staticmethod
    def _close_quietly(fd):
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass

    @staticmethod
    def _validate_parts(relative_path):
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise WorkspaceAccessDenied("A relative path is required")

        if "\x00" in relative_path:
            raise WorkspaceAccessDenied("Invalid path characters")

        # This service runs on Linux. Backslashes are rejected rather
        # than interpreted inconsistently as separators.
        if "\\" in relative_path:
            raise WorkspaceAccessDenied("Invalid path separator")

        path = Path(relative_path)

        if path.is_absolute():
            raise WorkspaceAccessDenied("Absolute paths are not allowed")

        parts = path.parts

        if not parts or any(part in ("", ".", "..") for part in parts):
            raise WorkspaceAccessDenied("Invalid workspace path")

        if parts[0] not in WorkspaceService.DIRECTORIES:
            raise WorkspaceAccessDenied(
                "File access is restricted to uploads, outputs and temp"
            )

        return parts

    def _open_root(self, create=False):
        """Open the configured root without following symlinks."""

        absolute = self.root
        parts = absolute.parts

        if not parts or parts[0] != "/":
            raise WorkspaceAccessDenied("Workspace root must be absolute")

        fd = os.open("/", self.DIR_FLAGS)

        try:
            for component in parts[1:]:
                try:
                    next_fd = os.open(
                        component,
                        self.DIR_FLAGS,
                        dir_fd=fd,
                    )
                except FileNotFoundError:
                    if not create:
                        raise

                    try:
                        os.mkdir(component, mode=0o700, dir_fd=fd)
                    except FileExistsError:
                        pass

                    next_fd = os.open(
                        component,
                        self.DIR_FLAGS,
                        dir_fd=fd,
                    )

                os.close(fd)
                fd = next_fd

            return fd

        except Exception:
            self._close_quietly(fd)
            raise

    def _open_user_directory(self, root_fd, user_id, create=False):
        name = self._normalize_user_id(user_id)

        try:
            return os.open(name, self.DIR_FLAGS, dir_fd=root_fd)
        except FileNotFoundError:
            if not create:
                raise WorkspaceAccessDenied("User workspace does not exist")

            try:
                os.mkdir(name, mode=0o700, dir_fd=root_fd)
            except FileExistsError:
                pass

            return os.open(name, self.DIR_FLAGS, dir_fd=root_fd)

    def _open_child_directory(self, parent_fd, name, create=False):
        try:
            return os.open(name, self.DIR_FLAGS, dir_fd=parent_fd)
        except FileNotFoundError:
            if not create:
                raise WorkspaceAccessDenied("Workspace directory does not exist")

            try:
                os.mkdir(name, mode=0o700, dir_fd=parent_fd)
            except FileExistsError:
                pass

            return os.open(name, self.DIR_FLAGS, dir_fd=parent_fd)

    def _open_workspace(self, user_id, create=False):
        """Return an open descriptor for the user's workspace."""

        root_fd = None

        try:
            root_fd = self._open_root(create=create)
            user_fd = self._open_user_directory(
                root_fd, user_id, create=create
            )
            return user_fd
        finally:
            self._close_quietly(root_fd)

    def initialize_user_workspace(self, user_id):
        """Create and initialize a user's isolated workspace."""

        user_fd = None

        try:
            user_fd = self._open_workspace(user_id, create=True)

            for name in self.DIRECTORIES:
                child_fd = self._open_child_directory(
                    user_fd, name, create=True
                )
                self._close_quietly(child_fd)

            return self.get_user_root(user_id)

        except OSError as exc:
            raise WorkspaceAccessDenied(
                "Unable to initialize secure workspace"
            ) from exc
        finally:
            self._close_quietly(user_fd)

    def _open_parent(self, user_id, parts, create=False):
        """Open the approved directory and nested parent directories."""

        user_fd = self._open_workspace(user_id, create=create)
        current_fd = user_fd

        try:
            for component in parts[:-1]:
                next_fd = self._open_child_directory(
                    current_fd,
                    component,
                    create=create,
                )

                if current_fd != user_fd:
                    self._close_quietly(current_fd)

                current_fd = next_fd

            if current_fd == user_fd:
                user_fd = None

            return current_fd, parts[-1]

        except Exception:
            if current_fd is not None:
                self._close_quietly(current_fd)
            raise
        finally:
            self._close_quietly(user_fd)

    def resolve_user_path(self, user_id, relative_path, must_exist=False):
        """Compatibility/validation helper.

        Actual reads and writes do not use this path-based result.
        """

        parts = self._validate_parts(relative_path)
        user_root = self.get_user_root(user_id)
        candidate = user_root.joinpath(*parts)

        try:
            resolved = candidate.resolve(strict=must_exist)
            resolved.relative_to(user_root)
        except (OSError, ValueError, RuntimeError):
            raise WorkspaceAccessDenied(
                "Requested path is outside the user workspace"
            ) from None

        return resolved

    def read_text(self, user_id, relative_path):
        parts = self._validate_parts(relative_path)
        parent_fd = None
        file_fd = None

        try:
            parent_fd, filename = self._open_parent(
                user_id, parts, create=False
            )

            file_fd = os.open(
                filename,
                self.FILE_FLAGS,
                dir_fd=parent_fd,
            )

            info = os.fstat(file_fd)

            if not stat.S_ISREG(info.st_mode):
                raise WorkspaceAccessDenied(
                    "Requested path is not a regular file"
                )

            if info.st_size > self.max_file_size_bytes:
                raise WorkspaceAccessDenied(
                    "File exceeds the configured size limit"
                )

            chunks = []
            total = 0

            while True:
                chunk = os.read(
                    file_fd,
                    min(65536, self.max_file_size_bytes + 1 - total),
                )

                if not chunk:
                    break

                total += len(chunk)

                if total > self.max_file_size_bytes:
                    raise WorkspaceAccessDenied(
                        "File exceeds the configured size limit"
                    )

                chunks.append(chunk)

            try:
                return b"".join(chunks).decode("utf-8")
            except UnicodeDecodeError:
                raise WorkspaceError(
                    "Workspace file is not valid UTF-8 text"
                ) from None

        except FileNotFoundError:
            raise WorkspaceAccessDenied("Requested workspace file does not exist") from None
        except OSError as exc:
            raise WorkspaceAccessDenied(
                "Secure workspace read failed"
            ) from exc
        finally:
            self._close_quietly(file_fd)
            self._close_quietly(parent_fd)

    def write_text(self, user_id, relative_path, content):
        if not isinstance(content, str):
            raise WorkspaceAccessDenied("File content must be text")

        encoded = content.encode("utf-8")

        if len(encoded) > self.max_file_size_bytes:
            raise WorkspaceAccessDenied(
                "Content exceeds the configured size limit"
            )

        parts = self._validate_parts(relative_path)
        parent_fd = None
        temporary_name = None
        temporary_fd = None

        try:
            parent_fd, filename = self._open_parent(
                user_id, parts, create=True
            )

            # Create the temporary file inside the already-open directory.
            temporary_name = (
                f".agentforge-{secrets.token_hex(16)}.tmp"
            )

            temporary_fd = os.open(
                temporary_name,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL
                | os.O_NOFOLLOW | os.O_CLOEXEC,
                0o600,
                dir_fd=parent_fd,
            )

            with os.fdopen(temporary_fd, "wb") as file:
                temporary_fd = None
                file.write(encoded)
                file.flush()
                os.fsync(file.fileno())

            # Atomic directory-relative rename. A destination symlink
            # is replaced as an entry; it is never followed.
            os.rename(
                temporary_name,
                filename,
                src_dir_fd=parent_fd,
                dst_dir_fd=parent_fd,
            )

            temporary_name = None

            return {
                "path": relative_path,
                "written": True,
                "characters": len(content),
                "bytes": len(encoded),
            }

        except OSError as exc:
            raise WorkspaceAccessDenied(
                "Secure workspace write failed"
            ) from exc
        finally:
            self._close_quietly(temporary_fd)

            if temporary_name is not None and parent_fd is not None:
                try:
                    os.unlink(temporary_name, dir_fd=parent_fd)
                except FileNotFoundError:
                    pass
                except OSError:
                    pass

            self._close_quietly(parent_fd)
