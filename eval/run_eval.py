import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlnlp import db
from sqlnlp.agent import Analyst

CASES_PATH = Path(__file__).resolve().parent / "cases.yaml"


def normalize_rows(result: dict) -> list[tuple]:
    """Turn a db.run_sql()-style result into an order-insensitive, tolerant
    representation for comparison: a sorted list of value tuples, with
    numbers rounded to 2 decimal places."""
    normalized = []
    for row in result["rows"]:
        values = []
        for col in result["columns"]:
            v = row[col]
            if isinstance(v, (int, float)):
                v = round(float(v), 2)
            else:
                v = str(v)
            values.append(v)
        normalized.append(tuple(values))
    return sorted(normalized, key=repr)


def run_case(analyst: Analyst, case: dict) -> dict:
    expected = db.run_sql(case["expected_sql"].strip())
    agent_result = analyst.ask(case["question"])

    passed = agent_result.sql_result is not None and normalize_rows(
        expected
    ) == normalize_rows(agent_result.sql_result)

    return {
        "id": case["id"],
        "question": case["question"],
        "passed": passed,
        "agent_sql": agent_result.sql,
        "usage": agent_result.usage,
    }


def main() -> None:
    cases = yaml.safe_load(CASES_PATH.read_text())
    analyst = Analyst()

    results = []
    start = time.monotonic()
    for case in cases:
        print(f"Running: {case['id']}...", flush=True)
        results.append(run_case(analyst, case))
    total_latency_s = time.monotonic() - start

    print("\n" + "=" * 72)
    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        print(f"[{status}] {r['id']}: {r['question']}")
        if not r["passed"]:
            print(f"       agent SQL: {r['agent_sql']}")

    passed = sum(r["passed"] for r in results)
    total_cost = sum(r["usage"]["total_cost_usd"] for r in results)
    total_tokens = sum(
        r["usage"]["total_input_tokens"] + r["usage"]["total_output_tokens"] for r in results
    )

    print("=" * 72)
    print(f"Accuracy: {passed}/{len(results)} ({100 * passed / len(results):.0f}%)")
    print(f"Total cost: ${total_cost:.4f}")
    print(f"Total tokens: {total_tokens}")
    print(f"Wall time: {total_latency_s:.1f}s")

    if passed < len(results):
        sys.exit(1)


if __name__ == "__main__":
    main()
