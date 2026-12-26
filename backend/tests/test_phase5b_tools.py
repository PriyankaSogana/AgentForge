import asyncio
import json

from core.agents import AgentRegistry, AgentTemplateLoader, AgentDelegator
from tools.document_reader.tool import DocumentReaderTool
from tools.data_analyzer.tool import DataAnalyzerTool


class FakeWorkspace:
    def __init__(self, content):
        self.content = content

    def read_text(self, user_id, path):
        assert user_id == "authenticated-user"
        assert path.startswith(("uploads/", "outputs/", "temp/"))
        return self.content


class Context:
    user_id = "authenticated-user"


def test_document_reader_reads_workspace_markdown_and_truncates():
    tool = DocumentReaderTool(FakeWorkspace("# Hello\nWorld"))
    result = asyncio.run(tool.execute(Context(), path="uploads/readme.md", max_chars=8))
    assert result.success is True
    assert result.output["content"] == "# Hello\n"
    assert result.output["truncated"] is True


def test_document_reader_rejects_unsupported_file_type():
    tool = DocumentReaderTool(FakeWorkspace("ignored"))
    result = asyncio.run(tool.execute(Context(), path="uploads/report.pdf"))
    assert result.success is False
    assert "Unsupported format" in result.error


def test_document_reader_requires_authenticated_user():
    tool = DocumentReaderTool(FakeWorkspace("hello"))
    result = asyncio.run(tool.execute(object(), path="uploads/a.txt"))
    assert result.success is False


def test_data_analyzer_profiles_csv_numeric_and_missing_values():
    csv_content = "name,age,score\nA,20,80\nB,30,90\nC,,70\n"
    tool = DataAnalyzerTool(FakeWorkspace(csv_content))
    result = asyncio.run(tool.execute(Context(), path="uploads/data.csv"))
    assert result.success is True
    assert result.output["row_count"] == 3
    assert result.output["column_profiles"]["age"]["missing_count"] == 1
    assert result.output["column_profiles"]["score"]["statistics"]["mean"] == 80.0


def test_data_analyzer_profiles_json_records():
    content = json.dumps({"records": [{"x": 1}, {"x": 3}]})
    tool = DataAnalyzerTool(FakeWorkspace(content))
    result = asyncio.run(tool.execute(Context(), path="uploads/data.json"))
    assert result.success is True
    assert result.output["column_profiles"]["x"]["statistics"]["median"] == 2.0


def test_data_analyzer_rejects_non_dataset_extension():
    tool = DataAnalyzerTool(FakeWorkspace("text"))
    result = asyncio.run(tool.execute(Context(), path="uploads/a.txt"))
    assert result.success is False


def test_template_loader_registers_document_specialist():
    registry = AgentTemplateLoader().load(AgentRegistry())
    agent = registry.get("Document Intelligence Agent")
    assert agent is not None
    assert "document_reader" in agent.allowed_tools


def test_delegator_routes_document_requests():
    registry = AgentTemplateLoader().load(AgentRegistry())
    agent = AgentDelegator(registry).delegate("Extract text from this document")
    assert agent.name == "Document Intelligence Agent"
