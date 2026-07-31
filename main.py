import base64
import sys
import time
from pathlib import Path

from sqlnlp.agent import Analyst

CHART_DIR = Path(__file__).resolve().parent / "charts_out"


def print_sql_result(result: dict) -> None:
    if not result["rows"]:
        print("(no rows)")
        return
    columns = result["columns"]
    widths = [
        max(len(c), max(len(str(row[c])) for row in result["rows"])) for c in columns
    ]
    header = "  ".join(c.ljust(w) for c, w in zip(columns, widths))
    print(header)
    print("  ".join("-" * w for w in widths))
    for row in result["rows"]:
        print("  ".join(str(row[c]).ljust(w) for c, w in zip(columns, widths)))
    if result["truncated"]:
        print(f"... (truncated to {result['row_count']} rows)")


def save_chart(chart_png_base64: str) -> Path:
    CHART_DIR.mkdir(exist_ok=True)
    path = CHART_DIR / f"chart_{int(time.time())}.png"
    path.write_bytes(base64.b64decode(chart_png_base64))
    return path


def run_once(analyst: Analyst, question: str) -> None:
    result = analyst.ask(question)

    print("\nSQL:")
    print(result.sql or "(no SQL was executed)")

    print("\nResult:")
    if result.sql_result:
        print_sql_result(result.sql_result)
    else:
        print("(no query result)")

    print("\nAnswer:")
    print(result.answer)

    if result.chart_png_base64:
        path = save_chart(result.chart_png_base64)
        print(f"\nChart saved to: {path}")

    u = result.usage
    print(
        f"\n[{u['num_api_calls']} API call(s), "
        f"{u['total_input_tokens']}+{u['total_output_tokens']} tokens, "
        f"${u['total_cost_usd']:.4f}, {u['total_latency_ms']:.0f} ms]"
    )


def main() -> None:
    analyst = Analyst()

    if len(sys.argv) > 1:
        run_once(analyst, " ".join(sys.argv[1:]))
        return

    print("Natural-language data analyst. Ask a question about the database.")
    print("Type 'exit' or 'quit' to stop.\n")
    while True:
        try:
            question = input("> ").strip()
        except EOFError:
            break
        if not question:
            continue
        if question.lower() in {"exit", "quit"}:
            break
        run_once(analyst, question)
        print()


if __name__ == "__main__":
    main()
