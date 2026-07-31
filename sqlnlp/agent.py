import time
from dataclasses import dataclass

import anthropic

from . import config
from .telemetry import RequestTelemetry
from .tools import TOOL_DEFS, ToolContext, execute_tool

SYSTEM_PROMPT = """\
You are a data analyst agent. A user asks a question in English about the data \
in a Postgres database, and your job is to answer it accurately using SQL.

Rules:
- Only read data. Never attempt to modify it — execute_sql only accepts SELECT/WITH.
- Don't guess table or column names. Use list_tables and get_schema to check the \
actual schema before writing a query.
- Prefer one focused execute_sql call that directly answers the question over many \
exploratory ones, but do explore the schema first if you're unsure of table/column names.
- Call render_chart only when a chart would genuinely help answer the question \
(e.g. a trend, a comparison across categories) — not for every question.
- Call final_answer exactly once, when you have the answer. State the answer \
plainly and concisely; you don't need to repeat the raw SQL or the full row \
dump in the answer text, since those are captured separately.
"""


@dataclass
class AgentResult:
    answer: str
    sql: str | None
    sql_result: dict | None
    chart_png_base64: str | None
    usage: dict


class Analyst:
    def __init__(self, model: str = config.MODEL_ID):
        self.model = model
        self.client = anthropic.Anthropic()

    def ask(self, question: str) -> AgentResult:
        telemetry = RequestTelemetry(question=question, model=self.model)
        ctx = ToolContext()
        messages = [{"role": "user", "content": question}]
        fallback_text = ""

        for _ in range(config.MAX_AGENT_ITERATIONS):
            start = time.monotonic()
            response = self.client.messages.create(
                model=self.model,
                max_tokens=config.MAX_TOKENS,
                system=SYSTEM_PROMPT,
                tools=TOOL_DEFS,
                messages=messages,
            )
            telemetry.record_call(response, (time.monotonic() - start) * 1000)

            fallback_text = "".join(
                block.text for block in response.content if block.type == "text"
            ) or fallback_text

            if response.stop_reason == "pause_turn":
                messages = [
                    {"role": "user", "content": question},
                    {"role": "assistant", "content": response.content},
                ]
                continue

            if response.stop_reason != "tool_use":
                break

            messages.append({"role": "assistant", "content": response.content})

            tool_results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                result_text, is_error = execute_tool(block.name, block.input, ctx)
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result_text,
                        "is_error": is_error,
                    }
                )
            messages.append({"role": "user", "content": tool_results})

            if ctx.final_answer is not None:
                break

        answer = ctx.final_answer or fallback_text or "I wasn't able to produce an answer."
        error = None if ctx.final_answer or fallback_text else "agent stopped without a final answer"
        telemetry.write_log(answer=answer, sql=ctx.last_sql, error=error)

        return AgentResult(
            answer=answer,
            sql=ctx.last_sql,
            sql_result=ctx.last_sql_result,
            chart_png_base64=ctx.chart_png_base64,
            usage=telemetry.summary(),
        )
