from ..agent_builder import AgentBuilder


def create():
    return AgentBuilder().create_agent(
        name="Document Intelligence Agent",
        role="Document Analyst",
        description=(
            "Reads authorized workspace text documents and extracts their "
            "contents for downstream analysis. Supported formats are TXT, "
            "Markdown, CSV and JSON."
        ),
        capabilities=[
            "document_intelligence",
            "document_extraction",
            "document_reading",
            "summarization",
        ],
        metadata={
            "built_in": True,
            "supported_formats": ["txt", "md", "markdown", "csv", "json"],
            "external_data_access": False,
        },
        allowed_tools=("document_reader",),
        required_permissions=("filesystem_access",),
        input_contract={"required": ["goal"], "type": "task"},
        output_contract={"required": ["result", "source_path"], "type": "document_analysis"},
    )
