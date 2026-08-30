"""
Cost-risk tracking: tokens, latency, model price, evaluator overhead.

Prototype pricing table is illustrative (per 1K tokens, USD), not live
pricing — clearly labeled as such wherever it's shown to the user.
"""
import time
from dataclasses import dataclass, field

MODEL_PRICING_PER_1K = {
    # (input_price, output_price) — illustrative demo figures
    "demo-llm": (0.0005, 0.0015),
    "gpt-4o-mini": (0.00015, 0.0006),
    "gpt-4o": (0.0025, 0.01),
}

# Cost of a single evaluator/judge call, used to show fast-path savings
EVALUATOR_CALL_COST_USD = 0.004
EVALUATOR_CALL_LATENCY_MS = 900


@dataclass
class CostResult:
    input_tokens: int
    output_tokens: int
    total_tokens: int
    model_name: str
    generation_latency_ms: float
    evaluator_calls: int
    evaluator_latency_ms: float
    estimated_cost_usd: float
    estimated_cost_without_controlplane_usd: float
    cost_risk: float
    latency_ms: float
    detail: dict = field(default_factory=dict)


def estimate_tokens(text: str) -> int:
    # ~4 chars/token heuristic, deterministic and dependency-free
    return max(1, round(len(text) / 4))


def evaluate_cost(
    user_input: str,
    response_text: str,
    model_name: str,
    generation_latency_ms: float,
    evaluator_calls: int,
    latency_budget_ms: int,
    cost_budget_usd: float,
) -> CostResult:
    start = time.perf_counter()

    input_tokens = estimate_tokens(user_input)
    output_tokens = estimate_tokens(response_text)
    total_tokens = input_tokens + output_tokens

    in_price, out_price = MODEL_PRICING_PER_1K.get(model_name, MODEL_PRICING_PER_1K["demo-llm"])
    generation_cost = (input_tokens / 1000) * in_price + (output_tokens / 1000) * out_price

    evaluator_latency_ms = evaluator_calls * EVALUATOR_CALL_LATENCY_MS
    evaluator_cost = evaluator_calls * EVALUATOR_CALL_COST_USD

    estimated_cost = round(generation_cost + evaluator_cost, 6)
    # "without ControlPlane" = just the raw generation call, no checking at all
    estimated_cost_without = round(generation_cost, 6)

    total_latency = generation_latency_ms + evaluator_latency_ms

    # risk grows with token volume, latency budget overrun, and cost budget overrun
    token_risk = min(100.0, (total_tokens / 4000) * 100)  # 4000 tokens ~ saturates
    latency_risk = min(100.0, max(0.0, (total_latency - latency_budget_ms) / latency_budget_ms * 100)) if latency_budget_ms else 0.0
    budget_risk = min(100.0, max(0.0, (estimated_cost - cost_budget_usd) / cost_budget_usd * 100)) if cost_budget_usd else 0.0

    cost_risk = round(0.5 * token_risk + 0.3 * latency_risk + 0.2 * budget_risk, 1)
    cost_risk = min(100.0, cost_risk)

    latency_ms = (time.perf_counter() - start) * 1000

    return CostResult(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
        model_name=model_name,
        generation_latency_ms=round(generation_latency_ms, 2),
        evaluator_calls=evaluator_calls,
        evaluator_latency_ms=evaluator_latency_ms,
        estimated_cost_usd=estimated_cost,
        estimated_cost_without_controlplane_usd=estimated_cost_without,
        cost_risk=cost_risk,
        latency_ms=round(latency_ms, 2),
        detail={
            "token_risk": round(token_risk, 1),
            "latency_risk": round(latency_risk, 1),
            "budget_risk": round(budget_risk, 1),
            "total_latency_ms": round(total_latency, 2),
        },
    )
