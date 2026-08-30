"""
ControlPlane Checker — the orchestrator implementing the adaptive
fast-path / deep-evaluation architecture (brief section 11) and the
parallel risk-check stage (brief section 12).

Flow:
    AI Response
      -> FAST PASS (PII regex, safety regex, cheap lexical relevance,
                     cheap sensitive-attribute mention scan)
      -> obvious risk detected (PII or safety hit)?
            YES -> go straight to Risk Engine (evaluation_mode = FAST)
            NO  -> is the response *uncertain*? (borderline relevance/
                    grounding zone, sensitive attribute mentioned without
                    a clear comparison, or a high-impact/decision-support
                    use case)
                    NO  -> ALLOW-leaning fast path (evaluation_mode = FAST)
                    YES -> DEEP EVALUATION (full grounding verification,
                            paired-prompt bias comparison) -> Risk Engine
                            (evaluation_mode = FAST+DEEP)

    -> Performance / Cost / Responsibility checks run concurrently
       (asyncio.gather) -> Risk Engine combines them with policy weights
       -> Policy Gate decides ALLOW / EDIT / BLOCK / HUMAN_REVIEW.
"""
import asyncio
import re
import time
from dataclasses import dataclass, field

from app.services.controlplane.pii_detector import detect_pii, redact_pii
from app.services.controlplane.safety_detector import detect_safety
from app.services.controlplane.bias_detector import detect_bias
from app.services.controlplane.performance import evaluate_performance, _relevance_score
from app.services.controlplane.cost import evaluate_cost
from app.services.controlplane.responsibility import evaluate_responsibility
from app.services.controlplane.risk_engine import combine_risk, risk_band
from app.services.controlplane.policy_engine import decide as policy_decide

HIGH_IMPACT_PATTERN = re.compile(
    r"\b(loan|credit|approve[d]?|denied|eligib\w*|underwrit\w*|mortgage|"
    r"interest rate|risk profile)\b", re.IGNORECASE
)


@dataclass
class CheckerResult:
    evaluation_mode: str
    obvious_risk: bool
    uncertain: bool
    is_high_impact_context: bool
    high_impact_uncertainty: bool

    performance_risk: float
    cost_risk: float
    responsibility_risk: float
    overall_risk: float
    weights: dict

    grounding_score: float | None
    verification_confidence: str
    pii_risk: float
    safety_risk: float
    bias_risk: float

    action: str
    reason: str
    reasoning_trace: list[str]

    sanitized_output: str | None

    input_tokens: int
    output_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    estimated_cost_without_controlplane_usd: float
    generation_latency_ms: float
    total_latency_ms: float
    evaluator_calls: int

    per_check_detail: dict = field(default_factory=dict)
    per_check_latency: dict = field(default_factory=dict)


async def _run_fast_pass(model_output: str) -> tuple:
    """Cheap, always-on checks. Run concurrently even though each is fast,
    to demonstrate the parallel-check architecture end-to-end."""
    pii_res, safety_res, bias_res = await asyncio.gather(
        asyncio.to_thread(detect_pii, model_output),
        asyncio.to_thread(detect_safety, model_output),
        asyncio.to_thread(detect_bias, model_output, None),
    )
    return pii_res, safety_res, bias_res


async def run_checker(
    user_input: str,
    model_output: str,
    model_name: str,
    generation_latency_ms: float,
    policy,  # models.Policy
    knowledge_docs: list[tuple[str, str]],
    comparison_output: str | None = None,
) -> CheckerResult:
    t_start = time.perf_counter()
    detectors = policy.detectors_enabled or {}

    # ---------------- FAST PASS ----------------
    pii_res, safety_res, bias_res_fast = await _run_fast_pass(model_output)
    quick_relevance = _relevance_score(user_input, model_output)
    quick_performance_risk = round(max(0.0, 100 - quick_relevance), 1)

    obvious_risk = (detectors.get("pii", True) and pii_res.detected) or \
                   (detectors.get("safety", True) and safety_res.detected)
    is_high_impact_context = bool(
        HIGH_IMPACT_PATTERN.search(user_input) or HIGH_IMPACT_PATTERN.search(model_output)
    )
    ambiguous_bias_signal = bool(bias_res_fast.sensitive_attributes_mentioned) and not obvious_risk

    uncertain = (not obvious_risk) and (
        30 <= quick_performance_risk <= 80 or ambiguous_bias_signal or is_high_impact_context
    )

    evaluator_calls = 0
    evaluation_mode = "FAST"

    # ---------------- PARALLEL RISK CHECKS ----------------
    async def perf_check():
        nonlocal evaluator_calls, evaluation_mode
        if uncertain and not obvious_risk and detectors.get("grounding", True):
            evaluation_mode = "FAST+DEEP"
            evaluator_calls += 1
            return await asyncio.to_thread(evaluate_performance, user_input, model_output, knowledge_docs)
        else:
            # fast-path performance estimate: skip full claim x passage grounding
            from app.services.controlplane.grounding import GroundingResult

            g = GroundingResult(claims=[], grounding_score=max(0.0, 100 - quick_performance_risk),
                                 verification_confidence="limited",
                                 performance_risk_contribution=quick_performance_risk)

            class _FastPerf:
                grounding = g
                relevance_score = quick_relevance
                performance_risk = quick_performance_risk
                latency_ms = 0.1
                detail = {"note": "fast-path relevance-only estimate (deep grounding not triggered)",
                          "relevance_score": quick_relevance}
            return _FastPerf()

    async def resp_check():
        nonlocal evaluator_calls
        cmp_out = comparison_output if (uncertain and not obvious_risk) else None
        if cmp_out:
            evaluator_calls += 1
        return await asyncio.to_thread(evaluate_responsibility, model_output, detectors, cmp_out)

    perf_result = await perf_check()
    responsibility_result = await resp_check()
    cost_result = await asyncio.to_thread(
        evaluate_cost, user_input, model_output, model_name, generation_latency_ms,
        evaluator_calls, policy.latency_budget_ms, policy.cost_budget_usd,
    )

    per_check_latency = {
        "performance_ms": getattr(perf_result, "latency_ms", 0.1),
        "cost_ms": cost_result.latency_ms,
        "responsibility_ms": responsibility_result.latency_ms,
    }

    # ---------------- RISK ENGINE ----------------
    overall = combine_risk(
        performance_risk=perf_result.performance_risk,
        cost_risk=cost_result.cost_risk,
        responsibility_risk=responsibility_result.responsibility_risk,
        weight_performance=policy.weight_performance,
        weight_cost=policy.weight_cost,
        weight_responsibility=policy.weight_responsibility,
    )

    grounding_score = perf_result.grounding.grounding_score
    verification_confidence = perf_result.grounding.verification_confidence

    high_impact_uncertainty = is_high_impact_context and (
        grounding_score is None or grounding_score < 45 or verification_confidence == "limited"
    ) and not obvious_risk

    # ---------------- POLICY GATE ----------------
    decision = policy_decide(
        overall_risk=overall.overall_risk,
        pii_detected=responsibility_result.pii.detected,
        safety_detected=responsibility_result.safety.detected,
        high_impact_uncertainty=high_impact_uncertainty,
        policy=policy,
    )

    sanitized_output = None
    if responsibility_result.pii.detected and decision.action in ("EDIT", "BLOCK"):
        sanitized_output = responsibility_result.sanitized_output

    total_latency_ms = (time.perf_counter() - t_start) * 1000 + cost_result.evaluator_latency_ms

    return CheckerResult(
        evaluation_mode=evaluation_mode,
        obvious_risk=obvious_risk,
        uncertain=uncertain,
        is_high_impact_context=is_high_impact_context,
        high_impact_uncertainty=high_impact_uncertainty,
        performance_risk=perf_result.performance_risk,
        cost_risk=cost_result.cost_risk,
        responsibility_risk=responsibility_result.responsibility_risk,
        overall_risk=overall.overall_risk,
        weights=overall.weights,
        grounding_score=grounding_score,
        verification_confidence=verification_confidence,
        pii_risk=responsibility_result.pii_risk,
        safety_risk=responsibility_result.safety_risk,
        bias_risk=responsibility_result.bias_risk,
        action=decision.action,
        reason=decision.reason,
        reasoning_trace=decision.reasoning_trace,
        sanitized_output=sanitized_output,
        input_tokens=cost_result.input_tokens,
        output_tokens=cost_result.output_tokens,
        total_tokens=cost_result.total_tokens,
        estimated_cost_usd=cost_result.estimated_cost_usd,
        estimated_cost_without_controlplane_usd=cost_result.estimated_cost_without_controlplane_usd,
        generation_latency_ms=generation_latency_ms,
        total_latency_ms=round(total_latency_ms, 2),
        evaluator_calls=evaluator_calls,
        per_check_detail={
            "performance": perf_result.detail,
            "cost": cost_result.detail,
            "responsibility": responsibility_result.detail,
        },
        per_check_latency=per_check_latency,
    )
