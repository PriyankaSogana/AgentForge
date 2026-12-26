from ..agent_builder import AgentBuilder


def create():
    return AgentBuilder().create_agent(
        name="Analysis Agent",
        role="Data Analyst",
        description=(
            "Profiles authorized CSV and JSON datasets and calculates "
            "deterministic descriptive statistics."
        ),
        capabilities=["analysis", "calculation", "dataset_profiling"],
        metadata={
            "built_in": True,
            "external_data_access": False,
            "analysis_is_deterministic": True,
        },
        allowed_tools=("data_analyzer", "calculator"),
        required_permissions=("filesystem_access",),
        input_contract={"required": ["goal"], "type": "task"},
        output_contract={"required": ["result", "evidence"], "type": "analysis"},
    )
