
import pytest
from uuid import uuid4

from core.security.workspace import (
    WorkspaceService,
    WorkspaceAccessDenied,
)


@pytest.fixture
def workspace(tmp_path):
    return WorkspaceService(root=tmp_path / "workspaces")


@pytest.fixture
def user_id():
    return str(uuid4())


def test_initializes_separate_user_directories(workspace, user_id):
    first = workspace.initialize_user_workspace(user_id)
    second = workspace.initialize_user_workspace(str(uuid4()))

    assert first != second

    for directory in ("uploads", "outputs", "temp"):
        assert (first / directory).is_dir()
        assert (second / directory).is_dir()


def test_write_and_read_file(workspace, user_id):
    workspace.initialize_user_workspace(user_id)

    workspace.write_text(
        user_id,
        "outputs/report.txt",
        "AgentForge workspace test",
    )

    result = workspace.read_text(
        user_id,
        "outputs/report.txt",
    )

    assert result == "AgentForge workspace test"


def test_rejects_missing_user_identity(workspace):
    with pytest.raises(WorkspaceAccessDenied):
        workspace.get_user_root(None)


def test_rejects_invalid_user_identity(workspace):
    with pytest.raises(WorkspaceAccessDenied):
        workspace.get_user_root("not-a-uuid")


@pytest.mark.parametrize(
    "path",
    [
        "../outside.txt",
        "../../etc/passwd",
        "/etc/passwd",
        "outputs/../../outside.txt",
    ],
)
def test_rejects_path_traversal(workspace, user_id, path):
    workspace.initialize_user_workspace(user_id)

    with pytest.raises(WorkspaceAccessDenied):
        workspace.resolve_user_path(user_id, path)


def test_prevents_cross_user_access(workspace):
    user_a = str(uuid4())
    user_b = str(uuid4())

    workspace.initialize_user_workspace(user_a)
    workspace.initialize_user_workspace(user_b)

    workspace.write_text(
        user_a,
        "outputs/private.txt",
        "User A private content",
    )

    with pytest.raises(WorkspaceAccessDenied):
        workspace.read_text(
            user_b,
            "../" + user_a + "/outputs/private.txt",
        )


def test_rejects_symlink_escape(workspace, user_id, tmp_path):
    workspace.initialize_user_workspace(user_id)

    outside = tmp_path / "outside"
    outside.mkdir()

    link = workspace.get_user_root(user_id) / "outputs" / "escape"
    link.symlink_to(outside, target_is_directory=True)

    with pytest.raises(WorkspaceAccessDenied):
        workspace.resolve_user_path(
            user_id,
            "outputs/escape/secret.txt",
        )


def test_rejects_oversized_content(tmp_path, user_id):
    service = WorkspaceService(root=tmp_path / "workspaces")
    service.max_file_size_bytes = 10

    with pytest.raises(WorkspaceAccessDenied):
        service.write_text(
            user_id,
            "outputs/large.txt",
            "This content is larger than ten bytes",
        )


def test_rejects_non_text_content(workspace, user_id):
    workspace.initialize_user_workspace(user_id)

    with pytest.raises(WorkspaceAccessDenied):
        workspace.write_text(
            user_id,
            "outputs/report.txt",
            {"invalid": "content"},
        )


def test_read_rejects_nested_directory_symlink(workspace, user_id, tmp_path):
    workspace.initialize_user_workspace(user_id)

    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("external secret", encoding="utf-8")

    nested_link = workspace.get_user_root(user_id) / "outputs" / "nested"
    nested_link.symlink_to(outside, target_is_directory=True)

    with pytest.raises(WorkspaceAccessDenied):
        workspace.read_text(user_id, "outputs/nested/secret.txt")


def test_write_rejects_nested_directory_symlink(workspace, user_id, tmp_path):
    workspace.initialize_user_workspace(user_id)

    outside = tmp_path / "outside"
    outside.mkdir()

    external_file = outside / "report.txt"
    external_file.write_text("original external content", encoding="utf-8")

    nested_link = workspace.get_user_root(user_id) / "outputs" / "nested"
    nested_link.symlink_to(outside, target_is_directory=True)

    with pytest.raises(WorkspaceAccessDenied):
        workspace.write_text(
            user_id,
            "outputs/nested/report.txt",
            "malicious overwrite",
        )

    assert external_file.read_text(encoding="utf-8") == "original external content"


def test_read_rejects_destination_file_symlink(workspace, user_id, tmp_path):
    workspace.initialize_user_workspace(user_id)

    outside_file = tmp_path / "external.txt"
    outside_file.write_text("external secret", encoding="utf-8")

    destination = workspace.get_user_root(user_id) / "outputs" / "report.txt"
    destination.symlink_to(outside_file)

    with pytest.raises(WorkspaceAccessDenied):
        workspace.read_text(user_id, "outputs/report.txt")

    assert outside_file.read_text(encoding="utf-8") == "external secret"


def test_write_replaces_destination_symlink_without_following_it(
    workspace, user_id, tmp_path
):
    workspace.initialize_user_workspace(user_id)

    outside_file = tmp_path / "external.txt"
    outside_file.write_text("original external content", encoding="utf-8")

    destination = workspace.get_user_root(user_id) / "outputs" / "report.txt"
    destination.symlink_to(outside_file)

    workspace.write_text(
        user_id,
        "outputs/report.txt",
        "safe workspace content",
    )

    assert not destination.is_symlink()
    assert destination.read_text(encoding="utf-8") == "safe workspace content"
    assert outside_file.read_text(encoding="utf-8") == "original external content"


def test_rejects_approved_directory_replaced_with_symlink(
    workspace, user_id, tmp_path
):
    workspace.initialize_user_workspace(user_id)

    user_root = workspace.get_user_root(user_id)
    outputs = user_root / "outputs"

    outside = tmp_path / "outside"
    outside.mkdir()

    external_file = outside / "report.txt"
    external_file.write_text("external content", encoding="utf-8")

    outputs.rename(user_root / "outputs-original")
    outputs.symlink_to(outside, target_is_directory=True)

    with pytest.raises(WorkspaceAccessDenied):
        workspace.write_text(
            user_id,
            "outputs/report.txt",
            "attempted overwrite",
        )

    assert external_file.read_text(encoding="utf-8") == "external content"


def test_concurrent_writes_are_atomic(workspace, user_id):
    workspace.initialize_user_workspace(user_id)

    destination = "outputs/concurrent.txt"

    payloads = [
        f"writer-{index}-" + (str(index) * 10000)
        for index in range(20)
    ]

    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(
            pool.map(
                lambda payload: workspace.write_text(
                    user_id, destination, payload
                ),
                payloads,
            )
        )

    assert all(result["written"] for result in results)

    final_content = workspace.read_text(user_id, destination)

    # Atomic replacement means the final file must equal one complete
    # writer payload, never a mixture or partial write.
    assert final_content in payloads



def test_read_rejects_oversized_file(tmp_path, user_id):
    service = WorkspaceService(root=tmp_path / "workspaces")
    service.max_file_size_bytes = 10
    service.initialize_user_workspace(user_id)

    oversized_file = (
        service.get_user_root(user_id) / "outputs" / "large.txt"
    )
    oversized_file.write_text(
        "This content exceeds ten bytes",
        encoding="utf-8",
    )

    with pytest.raises(WorkspaceAccessDenied):
        service.read_text(user_id, "outputs/large.txt")


@pytest.mark.parametrize(
    "operation",
    ["read", "write"],
)
@pytest.mark.parametrize(
    "path",
    [
        "../outside.txt",
        "../../etc/passwd",
        "/etc/passwd",
        "outputs/../../outside.txt",
    ],
)
def test_file_operations_reject_path_traversal(
    workspace, user_id, operation, path
):
    workspace.initialize_user_workspace(user_id)

    with pytest.raises(WorkspaceAccessDenied):
        if operation == "read":
            workspace.read_text(user_id, path)
        else:
            workspace.write_text(user_id, path, "malicious content")
