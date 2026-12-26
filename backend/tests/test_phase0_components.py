"""
Phase 0: component-level behaviour. No network, no real provider.
"""

import asyncio
import json

import pytest

from config.settings import settings
from core.providers import ProviderConfig
from core.providers.provider_types import ProviderResponse
from core.registry import ToolRegistry
from core.tools.tool_result import ToolResult
from core.reflection.reflection_engine import ReflectionEngine
from executor.tool_executor import ToolExecutor



# ---------------------------------------------------------------
# Gemini provider (Google Gen AI SDK stubbed)
# ---------------------------------------------------------------

import providers.gemini.provider as gemini_module
from providers.gemini import GeminiProvider
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock


class _Response:
    def __init__(self, text="hello", usage_metadata=None):
        self.text = text
        self.usage_metadata = usage_metadata


@pytest.fixture
def stub_sdk(monkeypatch):
    calls = {"get_model": 0, "generate": 0}

    client = MagicMock()

    async def fake_get_model(**kwargs):
        calls["get_model"] += 1
        return SimpleNamespace(name=kwargs["model"])

    async def fake_generate_content(**kwargs):
        calls["generate"] += 1
        return _Response(
            text="hello",
            usage_metadata=SimpleNamespace(
                prompt_token_count=10,
                candidates_token_count=20,
                total_token_count=30,
            ),
        )

    client.aio.models.get = AsyncMock(side_effect=fake_get_model)
    client.aio.models.generate_content = AsyncMock(
        side_effect=fake_generate_content
    )
    client.aio.aclose = AsyncMock()

    monkeypatch.setattr(
        gemini_module.genai,
        "Client",
        lambda **kwargs: client,
    )

    return {"client": client, "calls": calls}


def _provider(key):
    return GeminiProvider(
        ProviderConfig(
            name="gemini",
            model="test-model",
            api_key=key,
        )
    )


def test_gemini_without_key_is_unhealthy_and_does_not_configure_sdk(
    stub_sdk,
):
    provider = _provider(None)

    health = asyncio.run(provider.health_check())

    assert health.healthy is False
    assert "GEMINI_API_KEY" in health.message
    assert stub_sdk["calls"]["get_model"] == 0


def test_gemini_generate_without_key_raises_clear_error(stub_sdk):
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        asyncio.run(_provider(None).generate("hi", None))


def test_gemini_health_probe_success_and_caching(stub_sdk):
    provider = _provider("sk-SECRET")

    first = asyncio.run(provider.health_check())
    second = asyncio.run(provider.health_check())

    assert first.healthy is True
    assert second.healthy is True
    assert stub_sdk["calls"]["get_model"] == 1


def test_gemini_health_probe_failure_is_unhealthy_and_redacts_key(
    stub_sdk,
):
    client = stub_sdk["client"]

    async def fail_get_model(**kwargs):
        raise Exception("API key sk-SECRET is not valid")

    client.aio.models.get = AsyncMock(side_effect=fail_get_model)

    health = asyncio.run(_provider("sk-SECRET").health_check())

    assert health.healthy is False
    assert "sk-SECRET" not in health.message
    assert "***" in health.message


def test_gemini_health_probe_timeout(stub_sdk, monkeypatch):
    monkeypatch.setattr(
        settings,
        "PROVIDER_HEALTH_TIMEOUT_SECONDS",
        0.05,
    )

    client = stub_sdk["client"]

    async def slow_get_model(**kwargs):
        await asyncio.sleep(0.5)

    client.aio.models.get = AsyncMock(side_effect=slow_get_model)

    health = asyncio.run(_provider("test-key").health_check())

    assert health.healthy is False
    assert "timed out" in health.message


def test_gemini_blocked_response_raises_runtime_error(stub_sdk):
    client = stub_sdk["client"]

    client.aio.models.generate_content = AsyncMock(
        return_value=_Response(text=None)
    )

    with pytest.raises(RuntimeError, match="no text"):
        asyncio.run(_provider("test-key").generate("hi", None))


def test_gemini_generate_returns_provider_response(stub_sdk):
    result = asyncio.run(
        _provider("test-key").generate("hi", None)
    )

    assert result.content == "hello"
    assert result.provider == "gemini"
    assert result.model == "test-model"
    assert result.metadata["total_token_count"] == 30
    assert stub_sdk["calls"]["generate"] == 1



# ---------------------------------------------------------------
# Mock provider is test-only
# ---------------------------------------------------------------

def test_mock_provider_only_in_testing(monkeypatch):

    from providers.mock.provider import MockProvider

    config = ProviderConfig(name="mock", model="mock-model")

    MockProvider(config)  # ENVIRONMENT=testing -> allowed

    for env in ("development", "production"):

        monkeypatch.setattr(settings, "ENVIRONMENT", env)

        with pytest.raises(RuntimeError, match="test-only"):
            MockProvider(config)


# ---------------------------------------------------------------
# Tool registry: fake / unsandboxed tools are off by default
# ---------------------------------------------------------------
UNSAFE = {
    "http_client",
    "search",
}


def _tool_names(registry):
    tools = registry.list_tools()
    return {
        t if isinstance(t, str) else getattr(t, "name", str(t))
        for t in tools
    }


def test_network_tools_disabled_by_default():

    registry = ToolRegistry()
    registry.discover_tools()

    names = _tool_names(registry)

    assert "calculator" in names
    assert "web_search" in names
    assert names.isdisjoint(UNSAFE)


def test_network_tools_remain_disabled_even_with_unsafe_opt_in(monkeypatch):
    monkeypatch.setattr(settings, "ENABLE_UNSAFE_TOOLS", True)

    registry = ToolRegistry()
    registry.discover_tools()

    names = _tool_names(registry)

    assert "calculator" in names
    assert "web_search" in names
    assert names.isdisjoint(UNSAFE)


# ---------------------------------------------------------------
# ToolExecutor always returns ToolResult
# ---------------------------------------------------------------

class _FakeTool:
    input_schema = {"content": "str", "path": "str"}

    async def execute(self, context, **kwargs):
        return ToolResult(
            success=False, tool_name="fake", error="boom"
        )


class _FakeRegistry:
    def get(self, name):
        return _FakeTool()


def test_executor_invalid_input_returns_tool_result():

    class AuthorizationBypassToolExecutor(ToolExecutor):
        """Test-only bypass for validating invalid tool input."""

        async def _authorize_tool(self, tool_name, user_id):
            return True, None

    result = asyncio.run(
        AuthorizationBypassToolExecutor(_FakeRegistry()).execute(
            "fake", None, arguments={"path": "x"}
        )
    )

    assert isinstance(result, ToolResult)
    assert result.success is False
    assert "content" in result.error


class _Context:
    def get_last_tool_output(self):
        return None


def test_executor_does_not_log_success_for_failed_tool():

    result = asyncio.run(
        ToolExecutor(_FakeRegistry()).execute(
            "fake",
            _Context(),
            arguments={"content": "c", "path": "p"},
        )
    )

    assert result.success is False
    assert "fake failed" in result.logs
    assert "fake executed successfully" not in result.logs


# ---------------------------------------------------------------
# Reflection: unverifiable is never "success"
# ---------------------------------------------------------------

class _Provider:
    def __init__(self, content):
        self.content = content

    async def generate(self, prompt, context):
        return ProviderResponse(
            content=self.content, provider="t", model="t"
        )


from types import SimpleNamespace


def _reflect(provider, result="r"):
    task = SimpleNamespace(
        task_id="reflection-test-task",
        description="Complete the test goal",
        status="success",
        result=result,
        metadata={
            "success_criteria": {
                "description": "Complete the test goal",
                "checks": ["Execution returned a successful result."],
                "required_evidence": ["execution_result"],
                "metadata": {},
            }
        },
    )

    return asyncio.run(
        ReflectionEngine(provider).evaluate(
            "goal",
            result,
            None,
            tasks=[task],
        )
    )


def test_reflection_without_provider_is_not_success():

    outcome = _reflect(None)

    assert outcome["success"] is False
    assert outcome["verified"] is False


def test_reflection_unparseable_output_is_not_success():

    outcome = _reflect(_Provider("I think it went fine!"))

    assert outcome["success"] is False
    assert outcome["verified"] is False


@pytest.mark.parametrize(
    "payload", ['{"success": "yes"}', '{"reason": "ok"}', "[]"]
)
def test_reflection_requires_explicit_true(payload):

    assert _reflect(_Provider(payload))["success"] is False


def test_reflection_explicit_true_passes():

    outcome = _reflect(
        _Provider(
            '{"success": true, "verified": true, '
            '"retry": false, "reason": "ok"}'
        )
    )

    assert outcome["success"] is True
    assert outcome["verified"] is True
    assert outcome["retry"] is False


def test_reflection_prompt_truncates_huge_results():

    seen = {}

    class Spy:
        async def generate(self, prompt, context):
            seen["prompt"] = prompt
            return ProviderResponse(
                content='{"success": true, "verified": true, "retry": false}', provider="t", model="t"
            )

    _reflect(Spy(), result="x" * 100_000)

    assert len(seen["prompt"]) < 20_000


# ---------------------------------------------------------------
# Runtime: status reflects reality
# ---------------------------------------------------------------

from core.memory import (
    MemoryManager, WorkingMemory, SessionMemory,
    LongTermMemory, KnowledgeMemory,
)
from core.memory.memory_types import MemoryType
from core.planner import Planner
from core.runtime import RuntimeManager, AgentTask


class _Scripted:
    def __init__(self, selector, reflection):
        self.selector, self.reflection = selector, reflection

    async def generate(self, prompt, context):
        if "strict AI tool router" in prompt:
            out = self.selector
        elif "independent result evaluator" in prompt:
            out = self.reflection
        else:
            out = "answer"
        return ProviderResponse(content=out, provider="t", model="t")


def _runtime(provider):
    registry = ToolRegistry()
    registry.discover_tools()

    memory = MemoryManager()
    memory.register_memory(MemoryType.WORKING, WorkingMemory())
    memory.register_memory(MemoryType.SESSION, SessionMemory())
    memory.register_memory(MemoryType.LONG_TERM, LongTermMemory())
    memory.register_memory(MemoryType.KNOWLEDGE, KnowledgeMemory())

    manager = RuntimeManager()
    manager.initialize(
        memory=memory,
        provider=provider,
        tool_provider=provider,
        tools=registry,
        planner=Planner(),
    )
    return manager.get_runtime()


CALC = json.dumps(
    {
        "use_tool": True,
        "tool_name": "calculator",
        "arguments": {"expression": "800*0.15"},
    }
)


def test_runtime_completed_only_when_verified():

    runtime = _runtime(
        _Scripted(
            CALC,
            '{"success": true, "verified": true, '
            '"retry": false, "reason": "Calculation verified"}',
        )
    )

    result = asyncio.run(
        runtime.execute(AgentTask(task_id="t1", goal="calc"))
    )

    assert result["status"] == "completed"


def test_runtime_failed_when_reflection_unparseable():

    runtime = _runtime(_Scripted(CALC, "looks great!"))

    result = asyncio.run(
        runtime.execute(AgentTask(task_id="t2", goal="calc"))
    )

    assert result["status"] == "failed"


def test_runtime_summary_does_not_raise():

    summary = _runtime(_Scripted(CALC, "{}")).summary

    assert summary["state"]


def test_workflow_runner_survives_failure_without_context():

    from core.runtime import (
        TaskDispatcher, RuntimeTask, WorkflowRunner
    )

    dispatcher = TaskDispatcher()
    dispatcher.add_task(
        RuntimeTask(task_id="1", description="d")
    )

    results = asyncio.run(WorkflowRunner(dispatcher).run(None))

    assert len(results) == 1
    assert "error" in results[0]


# ---------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------

def test_persistence_clear_and_configurable_path(tmp_path):

    from core.persistence.sqlite_repository import SQLiteRepository
    from core.persistence.persistence_manager import PersistenceManager

    manager = PersistenceManager()

    manager.save("k", {"v": 1})
    assert manager.get("k") == {"v": 1}

    manager.clear()
    assert manager.get("k") is None

    repo = SQLiteRepository(str(tmp_path / "x.db"))
    repo.save("a", 1)
    repo.clear()
    assert repo.all() == {}
    repo.close()
    manager.close()

    assert not (tmp_path.parent / "agentforge.db").exists()


def test_configure_logging_is_importable_and_idempotent():

    from config.logging import configure_logging

    configure_logging()
    configure_logging("DEBUG")


# ---------------------------------------------------------------
# Startup must never block on a slow provider API
# ---------------------------------------------------------------

def test_provider_probes_run_concurrently():

    import time
    from core.providers import ProviderManager
    from core.providers.provider_types import ProviderHealth

    class Slow:
        async def health_check(self):
            await asyncio.sleep(0.3)
            return ProviderHealth(
                name="s", healthy=True, message="ok"
            )

    manager = ProviderManager()
    manager.providers = {"a": Slow(), "b": Slow(), "c": Slow()}

    started = time.monotonic()
    result = asyncio.run(manager.health_status())
    elapsed = time.monotonic() - started

    assert set(result) == {"a", "b", "c"}
    assert elapsed < 0.7  # sequential would be ~0.9s


def test_app_startup_does_not_wait_for_provider_probe(
    stub_sdk, monkeypatch
):
    import time
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "some-key")

    async def slow_get_model(**kwargs):
        await asyncio.sleep(3)

    stub_sdk["client"].aio.models.get = AsyncMock(
        side_effect=slow_get_model
    )

    started = time.monotonic()

    with TestClient(app):
        elapsed = time.monotonic() - started

    assert elapsed < 2.0
