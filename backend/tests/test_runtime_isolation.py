"""
Phase 0: per-run engine isolation.

Regression test for a defect reproduced in the audit: two concurrent
executions on one shared RuntimeEngine made one of them fail with
"Invalid transition: COMPLETED -> REFLECTING", and pending tasks
leaked between requests.

The provider here is a *test double* that routes by prompt; the
planner, registry, tool executor, runner, memory and reflection
code under test are the real implementations.
"""

import asyncio
import json
import re

import pytest

from core.memory import (
    KnowledgeMemory,
    LongTermMemory,
    MemoryManager,
    SessionMemory,
    WorkingMemory,
)
from core.memory.memory_types import MemoryType
from core.planner import Planner
from core.providers.provider_types import ProviderResponse
from core.registry import ToolRegistry
from core.runtime import AgentTask, RuntimeManager


class SlowRoutingProvider:
    """Yields to the event loop on every call to force interleaving."""

    name = "test-double"

    async def generate(self, prompt, context):

        await asyncio.sleep(0.02)

        if "Available Tools" in prompt:

            task = re.search(
                r"User Task:\s*(.+?)\s*Available Tools",
                prompt,
                re.S,
            ).group(1)

            number = "111" if "ALPHA" in task else "222"

            content = json.dumps(
                {
                    "use_tool": True,
                    "tool_name": "calculator",
                    "arguments": {"expression": f"{number}*1"},
                    "reason": "test",
                }
            )

        else:

            content = json.dumps(
                {
                    "success": True,
                    "verified": True,
                    "reason": "Execution evidence verified successfully.",
                    "retry": False,
                }
            )
        return ProviderResponse(
            content=content, provider="test-double", model="x"
        )

    async def health_check(self):
        return None


def _manager():

    registry = ToolRegistry()
    registry.discover_tools()

    memory = MemoryManager()
    memory.register_memory(MemoryType.WORKING, WorkingMemory())
    memory.register_memory(MemoryType.SESSION, SessionMemory())
    memory.register_memory(MemoryType.LONG_TERM, LongTermMemory())
    memory.register_memory(MemoryType.KNOWLEDGE, KnowledgeMemory())

    provider = SlowRoutingProvider()

    manager = RuntimeManager()
    manager.initialize(
        memory=memory,
        provider=provider,
        tool_provider=provider,
        tools=registry,
        planner=Planner(),
    )

    return manager


def _tool_outputs(result):

    outputs = []

    for task_result in result["result"]:
        for item in task_result:
            outputs.append(item["result"].output)

    return outputs


def test_create_runtime_returns_independent_engines():

    manager = _manager()

    first = manager.create_runtime()
    second = manager.create_runtime()

    assert first is not second
    assert first is not manager.get_runtime()
    assert first.dispatcher is not second.dispatcher
    assert first.lifecycle is not second.lifecycle

    # Shared, stateless dependencies are still shared.
    assert first.tools is second.tools
    assert first.provider is second.provider


def test_create_runtime_requires_initialization():

    with pytest.raises(RuntimeError):
        RuntimeManager().create_runtime()


@pytest.mark.asyncio
async def test_concurrent_runs_do_not_interfere():

    manager = _manager()

    first = manager.create_runtime()
    second = manager.create_runtime()

    result_a, result_b = await asyncio.gather(
        first.execute(
            AgentTask(task_id="a", goal="ALPHA calculate this")
        ),
        second.execute(
            AgentTask(task_id="b", goal="BRAVO calculate that")
        ),
    )

    assert result_a["status"] == "completed", result_a
    assert result_b["status"] == "completed", result_b

    # Each run saw only its own work.
    assert _tool_outputs(result_a) == [{"value": 111}]
    assert _tool_outputs(result_b) == [{"value": 222}]


@pytest.mark.asyncio
async def test_many_concurrent_runs_all_complete():

    manager = _manager()

    results = await asyncio.gather(
        *[
            manager.create_runtime().execute(
                AgentTask(
                    task_id=f"t{index}",
                    goal=("ALPHA" if index % 2 else "BRAVO") + " calc",
                )
            )
            for index in range(8)
        ]
    )

    assert all(r["status"] == "completed" for r in results)

    for index, result in enumerate(results):
        expected = 111 if index % 2 else 222
        assert _tool_outputs(result) == [{"value": expected}]


def test_execute_endpoint_uses_a_fresh_engine_per_request(monkeypatch):

    from types import SimpleNamespace
    from uuid import uuid4

    from fastapi.testclient import TestClient

    from app.main import app
    from api.auth.dependencies import get_current_user
    from core.runtime import RuntimeManager as Manager

    created = []
    original = Manager.create_runtime

    def spy(self, user_id=None):
        engine = original(self, user_id=user_id)
        created.append(engine)
        return engine

    monkeypatch.setattr(Manager, "create_runtime", spy)

    app.dependency_overrides[get_current_user] = lambda: (
        SimpleNamespace(
            id=uuid4(),
            username="runtime_isolation_test",
        )
    )

    try:
        with TestClient(app) as client:
            first_response = client.post(
                "/runtime/execute",
                params={"goal": "one"},
            )
            second_response = client.post(
                "/runtime/execute",
                params={"goal": "two"},
            )

        assert first_response.status_code == 200
        assert second_response.status_code == 200

    finally:
        app.dependency_overrides.pop(
            get_current_user,
            None,
        )

    assert len(created) == 2
    assert created[0] is not created[1]
