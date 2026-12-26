from core.agents import AgentBuilder, AgentDelegator, AgentRegistry, AgentTemplateLoader
from core.agents.agent_types import AgentTask


def test_builtin_templates_register_and_expose_truthful_capabilities():
    registry = AgentTemplateLoader().load(AgentRegistry())
    assert len(registry.all()) == 6
    research = registry.get("Research Agent")
    assert research is not None
    assert research.metadata["live_web_search_enabled"] is True
    assert research.metadata["external_data_access"] is True
    assert "web_search" in research.allowed_tools
    assert "internet_access" in research.required_permissions
    assert "web_search" not in [cap.name for cap in research.capabilities]
    assert registry.get("Document Intelligence Agent") is not None


def test_registry_rejects_duplicate_names():
    registry = AgentRegistry()
    builder = AgentBuilder()
    registry.register(builder.create_agent(
        name="One", role="Role", description="Description", capabilities=["analysis"]
    ))
    try:
        registry.register(builder.create_agent(
            name="one", role="Role", description="Description", capabilities=["analysis"]
        ))
    except ValueError:
        pass
    else:
        raise AssertionError("Duplicate agent name was accepted")


def test_delegator_routes_and_does_not_pick_arbitrary_fallback():
    registry = AgentTemplateLoader().load(AgentRegistry())
    delegator = AgentDelegator(registry)
    assert delegator.delegate("Please calculate the average").name == "Analysis Agent"
    assert delegator.delegate("Please draft a report").name == "Writer Agent"
    assert delegator.delegate("Extract text from the attached document").name == "Document Intelligence Agent"
    assert delegator.delegate("Do an unrelated task") is None


def test_agent_task_requires_goal():
    try:
        AgentTask(task_id="x", goal="  ")
    except ValueError:
        pass
    else:
        raise AssertionError("Empty task goal was accepted")


def test_agent_builder_rejects_duplicate_capabilities():
    try:
        AgentBuilder().create_agent(
            name="Bad", role="Role", description="Description",
            capabilities=["analysis", "analysis"],
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Duplicate capabilities were accepted")
