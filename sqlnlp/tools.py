from dataclasses import dataclass, field

from . import charts, db

TOOL_DEFS = [
    {
        "name": "list_tables",
        "description": "List all tables available in the database's public schema.",
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "get_schema",
        "description": "Get column names and types for a specific table.",
        "input_schema": {
            "type": "object",
            "properties": {
                "table_name": {"type": "string", "description": "Table to describe."}
            },
            "required": ["table_name"],
            "additionalProperties": False,
        },
    },
    {
        "name": "execute_sql",
        "description": (
            "Run a read-only SQL query (SELECT or WITH ... SELECT only) against the "
            "database and return its columns and rows. Use this to explore data and "
            "to compute the final answer. Results are capped at a fixed row limit."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The SQL statement to run."}
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "render_chart",
        "description": (
            "Render a bar or line chart from labeled numeric data to include "
            "alongside the final answer. Call this only when a visualization "
            "would help answer the question."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "chart_type": {"type": "string", "enum": ["bar", "line"]},
                "title": {"type": "string"},
                "x_label": {"type": "string"},
                "y_label": {"type": "string"},
                "labels": {"type": "array", "items": {"type": "string"}},
                "values": {"type": "array", "items": {"type": "number"}},
            },
            "required": ["chart_type", "title", "x_label", "y_label", "labels", "values"],
            "additionalProperties": False,
        },
    },
    {
        "name": "final_answer",
        "description": (
            "Call this exactly once, when ready, to deliver the final natural-language "
            "answer to the user's question. The SQL you last ran via execute_sql and any "
            "chart you rendered are attached automatically — do not repeat them here."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "answer": {
                    "type": "string",
                    "description": "The natural-language answer to the user's question.",
                }
            },
            "required": ["answer"],
            "additionalProperties": False,
        },
    },
]


@dataclass
class ToolContext:
    """Tracks state across a single agent run: the last SQL executed, the last
    chart rendered, and the final answer once the model calls final_answer."""

    last_sql: str | None = None
    last_sql_result: dict | None = None
    chart_png_base64: str | None = None
    final_answer: str | None = None


def execute_tool(name: str, tool_input: dict, ctx: ToolContext) -> tuple[str, bool]:
    """Execute one tool call. Returns (result_text, is_error)."""
    try:
        if name == "list_tables":
            return ", ".join(db.list_tables()), False

        if name == "get_schema":
            columns = db.get_schema(tool_input["table_name"])
            lines = [f"{c['column_name']} ({c['data_type']})" for c in columns]
            return "\n".join(lines), False

        if name == "execute_sql":
            result = db.run_sql(tool_input["query"])
            ctx.last_sql = tool_input["query"]
            ctx.last_sql_result = result
            if not result["rows"]:
                return "Query ran successfully and returned no rows.", False
            header = ", ".join(result["columns"])
            body = "\n".join(", ".join(str(row[c]) for c in result["columns"]) for row in result["rows"])
            note = " (truncated)" if result["truncated"] else ""
            return f"{header}\n{body}\n[{result['row_count']} rows{note}]", False

        if name == "render_chart":
            ctx.chart_png_base64 = charts.render_chart(
                chart_type=tool_input["chart_type"],
                title=tool_input["title"],
                x_label=tool_input["x_label"],
                y_label=tool_input["y_label"],
                labels=tool_input["labels"],
                values=tool_input["values"],
            )
            return "Chart rendered.", False

        if name == "final_answer":
            ctx.final_answer = tool_input["answer"]
            return "Answer recorded.", False

        return f"Unknown tool: {name}", True
    except Exception as exc:  # tool errors are reported back to the model, not raised
        return f"Error: {exc}", True
