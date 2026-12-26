from ..agent_builder import AgentBuilder


def create():
    return AgentBuilder().create_agent(
        name="Writer Agent",
        role="Technical Writer",
        description="Drafts reports and documents from information supplied by authorized workflow steps.",
        capabilities=["writing", "documentation"],
        metadata={"built_in": True, "filesystem_access": False},
        allowed_tools=(),
        input_contract={"required": ["goal"], "type": "task"},
        output_contract={"required": ["result", "source_basis"], "type": "document"},
    )
