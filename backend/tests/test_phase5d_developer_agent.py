from types import SimpleNamespace

from core.agents.agent_delegator import AgentDelegator
from core.agents.agent_registry import AgentRegistry
from core.agents.agent_template_loader import AgentTemplateLoader


def _registry():
    return AgentTemplateLoader().load(AgentRegistry())


def test_developer_agent_is_registered_with_bounded_capabilities():
    agent = _registry().get("Developer Agent")

    assert agent is not None
    assert "developer" in [cap.name for cap in agent.capabilities]
    assert set(agent.allowed_tools) == {
        "file_reader",
        "file_writer",
        "document_reader",
        "code_executor",
    }
    assert set(agent.required_permissions) == {
        "filesystem_access",
        "code_execution",
    }
    assert agent.metadata["workspace_only"] is True
    assert agent.metadata["shell_execution_enabled"] is False
    assert agent.metadata["test_execution_enabled"] is True
    assert agent.metadata["host_repository_access"] is False


def test_developer_tasks_route_to_developer_agent_before_generic_agents():
    delegator = AgentDelegator(_registry())

    for goal in (
        "Debug this Python stack trace",
        "Refactor the authentication module",
        "Implement code to validate uploaded files",
        "Fix bug in the API response handler",
    ):
        selected = delegator.delegate(SimpleNamespace(goal=goal, metadata={}))
        assert selected is not None
        assert selected.name == "Developer Agent"


def test_existing_specialist_routing_is_preserved():
    delegator = AgentDelegator(_registry())

    assert delegator.delegate("Analyze this CSV dataset").name == "Analysis Agent"
    assert delegator.delegate("Research current vector database options").name == "Research Agent"
    assert delegator.delegate("Draft a technical report").name == "Writer Agent"
    assert delegator.delegate("Read this PDF document").name == "Document Intelligence Agent"


def test_preferred_agent_metadata_takes_precedence():
    delegator = AgentDelegator(_registry())
    task = SimpleNamespace(
        goal="Analyze this dataset",
        metadata={"preferred_agent": "Developer Agent"},
    )

    assert delegator.delegate(task).name == "Developer Agent"
