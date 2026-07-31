import json
import time
import uuid
from dataclasses import dataclass, field

from . import config


def cost_for(model: str, input_tokens: int, output_tokens: int) -> float:
    prices = config.PRICING_PER_MILLION.get(model)
    if prices is None:
        return 0.0
    return (input_tokens / 1_000_000) * prices["input"] + (
        output_tokens / 1_000_000
    ) * prices["output"]


@dataclass
class ApiCallRecord:
    input_tokens: int
    output_tokens: int
    cache_creation_input_tokens: int
    cache_read_input_tokens: int
    latency_ms: float
    stop_reason: str
    cost_usd: float


@dataclass
class RequestTelemetry:
    """Accumulates per-call usage/latency/cost for one agent.ask() request."""

    question: str
    model: str
    request_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    calls: list[ApiCallRecord] = field(default_factory=list)
    _start: float = field(default_factory=time.monotonic)

    def record_call(self, response, latency_ms: float) -> ApiCallRecord:
        usage = response.usage
        cost = cost_for(self.model, usage.input_tokens, usage.output_tokens)
        record = ApiCallRecord(
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cache_creation_input_tokens=getattr(usage, "cache_creation_input_tokens", 0) or 0,
            cache_read_input_tokens=getattr(usage, "cache_read_input_tokens", 0) or 0,
            latency_ms=latency_ms,
            stop_reason=response.stop_reason,
            cost_usd=cost,
        )
        self.calls.append(record)
        return record

    @property
    def total_input_tokens(self) -> int:
        return sum(c.input_tokens for c in self.calls)

    @property
    def total_output_tokens(self) -> int:
        return sum(c.output_tokens for c in self.calls)

    @property
    def total_cost_usd(self) -> float:
        return sum(c.cost_usd for c in self.calls)

    @property
    def total_latency_ms(self) -> float:
        return (time.monotonic() - self._start) * 1000

    def summary(self) -> dict:
        return {
            "request_id": self.request_id,
            "model": self.model,
            "num_api_calls": len(self.calls),
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_cost_usd": round(self.total_cost_usd, 6),
            "total_latency_ms": round(self.total_latency_ms, 1),
        }

    def write_log(self, answer: str | None, sql: str | None, error: str | None = None) -> None:
        entry = {
            "request_id": self.request_id,
            "question": self.question,
            "answer": answer,
            "sql": sql,
            "error": error,
            "model": self.model,
            "calls": [vars(c) for c in self.calls],
            **self.summary(),
        }
        log_path = config.LOG_DIR / "requests.jsonl"
        with open(log_path, "a") as f:
            f.write(json.dumps(entry) + "\n")
