"""Deterministic CSV/JSON profiling and descriptive statistics."""
import csv
import io
import json
import math
import statistics
from collections import Counter
from pathlib import PurePosixPath

from core.base.base_tool import BaseTool
from core.security.workspace import (
    WorkspaceAccessDenied,
    WorkspaceError,
    WorkspaceService,
)
from core.tools.tool_result import ToolResult


class DataAnalyzerTool(BaseTool):
    MAX_ROWS = 50000
    MAX_COLUMNS = 200
    SAMPLE_ROWS = 10

    def __init__(self, workspace_service=None):
        self.workspace_service = workspace_service or WorkspaceService()

    @property
    def name(self):
        return "data_analyzer"

    @property
    def category(self):
        return "data_analysis"

    @property
    def description(self):
        return (
            "Profiles CSV or JSON datasets in the authenticated user's "
            "isolated workspace, including row counts, missing values, "
            "numeric descriptive statistics and sample records."
        )

    @property
    def capabilities(self):
        return [
            "analyze csv",
            "analyze json dataset",
            "profile dataset",
            "calculate descriptive statistics",
            "identify missing values",
            "inspect dataset columns",
        ]

    @property
    def input_schema(self):
        return {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
            "additionalProperties": False,
        }

    @staticmethod
    def _number(value):
        if value is None or isinstance(value, bool):
            return None
        if isinstance(value, (int, float)):
            number = float(value)
        elif isinstance(value, str) and value.strip():
            try:
                number = float(value.strip().replace(",", ""))
            except ValueError:
                return None
        else:
            return None
        return number if math.isfinite(number) else None

    @staticmethod
    def _missing(value):
        return value is None or (isinstance(value, str) and not value.strip())

    def _load_rows(self, content, extension):
        if extension == ".csv":
            reader = csv.DictReader(io.StringIO(content))
            if not reader.fieldnames:
                raise ValueError("CSV file must contain a header row")
            if len(reader.fieldnames) > self.MAX_COLUMNS:
                raise ValueError(f"Dataset exceeds {self.MAX_COLUMNS} columns")
            rows = []
            for index, row in enumerate(reader):
                if index >= self.MAX_ROWS:
                    break
                rows.append(dict(row))
            return list(reader.fieldnames), rows, len(rows) == self.MAX_ROWS

        parsed = json.loads(content)
        if isinstance(parsed, dict) and isinstance(parsed.get("records"), list):
            parsed = parsed["records"]
        if isinstance(parsed, dict):
            parsed = [parsed]
        if not isinstance(parsed, list) or any(not isinstance(row, dict) for row in parsed):
            raise ValueError("JSON must contain an object, an array of objects, or a records array")
        columns = []
        for row in parsed[:self.MAX_ROWS]:
            for key in row:
                if str(key) not in columns:
                    columns.append(str(key))
        if len(columns) > self.MAX_COLUMNS:
            raise ValueError(f"Dataset exceeds {self.MAX_COLUMNS} columns")
        rows = [{column: row.get(column) for column in columns} for row in parsed[:self.MAX_ROWS]]
        return columns, rows, len(parsed) > self.MAX_ROWS

    def _profile(self, columns, rows, truncated):
        profile = {}
        for column in columns:
            values = [row.get(column) for row in rows]
            present = [value for value in values if not self._missing(value)]
            numeric = [number for value in present if (number := self._number(value)) is not None]
            item = {
                "non_missing_count": len(present),
                "missing_count": len(values) - len(present),
                "unique_count": len({str(value) for value in present}),
            }
            # Treat a column as numeric only when every present value parses.
            if present and len(numeric) == len(present):
                item["type"] = "numeric"
                item["statistics"] = {
                    "count": len(numeric),
                    "min": min(numeric),
                    "max": max(numeric),
                    "mean": statistics.fmean(numeric),
                    "median": statistics.median(numeric),
                    "standard_deviation": statistics.stdev(numeric) if len(numeric) > 1 else 0.0,
                }
            else:
                item["type"] = "categorical"
                counts = Counter(str(value) for value in present)
                item["top_values"] = [
                    {"value": value, "count": count}
                    for value, count in counts.most_common(5)
                ]
            profile[column] = item
        return {
            "row_count": len(rows),
            "column_count": len(columns),
            "columns": columns,
            "column_profiles": profile,
            "sample_rows": rows[:self.SAMPLE_ROWS],
            "truncated_at_row_limit": truncated,
            "analysis_method": "deterministic_descriptive_statistics",
        }

    async def execute(self, context, **kwargs):
        path = kwargs.get("path")
        user_id = getattr(context, "user_id", None)
        if not user_id:
            return ToolResult(False, self.name, error="Authenticated user identity is required")
        if not isinstance(path, str) or not path.strip():
            return ToolResult(False, self.name, error="A workspace-relative dataset path is required")

        extension = PurePosixPath(path).suffix.lower()
        if extension not in {".csv", ".json"}:
            return ToolResult(False, self.name, input={"path": path},
                              error="Unsupported dataset format. Use CSV or JSON.")
        try:
            content = self.workspace_service.read_text(user_id, path)
            columns, rows, truncated = self._load_rows(content, extension)
            output = self._profile(columns, rows, truncated)
            output["path"] = path
            output["format"] = extension.lstrip(".")
            return ToolResult(
                True, self.name, input={"path": path}, output=output,
                metadata={"source": "authenticated_user_workspace"},
            )
        except WorkspaceAccessDenied:
            return ToolResult(False, self.name, input={"path": path},
                              error="Dataset access denied by workspace security policy")
        except WorkspaceError:
            return ToolResult(False, self.name, input={"path": path},
                              error="Workspace dataset operation failed")
        except (OSError, UnicodeError):
            return ToolResult(False, self.name, input={"path": path},
                              error="Unable to read the requested dataset")
        except (ValueError, json.JSONDecodeError, csv.Error):
            return ToolResult(False, self.name, input={"path": path},
                              error="Dataset is malformed or exceeds supported structure")

    async def health_check(self):
        return {"healthy": True, "message": "CSV/JSON data analyzer initialized"}
