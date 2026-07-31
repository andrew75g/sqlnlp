# Project: Natural-language data analyst (text-to-SQL agent). 

User asks a question in English → agent writes SQL → runs it against a real database → returns a validated answer plus a chart. Portfolio project targeting AI engineer / software roles.

Why this one: Reuses the agentic-loop pattern from my existing Financial Market Intelligence Agent (Claude + custom tools, Flask API, Node frontend). It's an in-demand "analytics copilot" pattern and naturally evaluable — does the SQL run, does it return the right answer.

Things to build in from the start (these were the gaps in my last project): a real evaluation harness, actual deployment to a live URL, and cost/latency/token logging.

My stack: Python, Anthropic SDK, Flask; comfortable with the agent-loop + custom-tools structure.

## Getting started

1. Copy `.env.example` to `.env` and fill in `ANTHROPIC_API_KEY` (or run `ant auth login`) and `DATABASE_URL` if your dvdrental database isn't at the default `postgresql://postgres@localhost:5432/dvdrental`.
2. `uv sync`
3. `uv run main.py` — starts an interactive prompt; asks a question, prints the SQL that ran, the raw query result, the natural-language answer, and a saved chart path if one was generated. Pass the question as an argument instead (`uv run main.py "How many films are there?"`) for a single one-shot run.
4. `uv run python app.py` — starts the Flask API (`POST /api/ask {"question": "..."}`, `GET /healthz`) for the "live URL" deployment goal.
5. `uv run python eval/run_eval.py` — runs the evaluation harness (`eval/cases.yaml`) against the agent and reports accuracy, cost, and token usage.

Every request is logged as a JSON line in `logs/requests.jsonl` with per-call token usage, cost, and latency.

See `CLAUDE.md` for architecture details.
