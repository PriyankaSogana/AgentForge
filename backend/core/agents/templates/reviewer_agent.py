from ..agent_builder import AgentBuilder


def create():
    return AgentBuilder().create_agent(
        name="Reviewer Agent",
        role="Quality Reviewer",
        description="Checks supplied outputs for completeness, consistency and evidence gaps.",
        capabilities=["review", "validation"],
        metadata={"built_in": True, "independent_verification": False},
        allowed_tools=(),
        input_contract={"required": ["goal"], "type": "task"},
        output_contract={"required": ["result", "issues", "evidence_gaps"], "type": "review"},
    )
