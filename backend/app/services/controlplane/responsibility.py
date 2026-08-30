"""
Responsibility-risk evaluation: combines PII/privacy, safety, and bias risk.
"""
import time
from dataclasses import dataclass, field

from app.services.controlplane.pii_detector import detect_pii, redact_pii, PIIResult
from app.services.controlplane.safety_detector import detect_safety, SafetyResult
from app.services.controlplane.bias_detector import detect_bias, BiasResult


@dataclass
class ResponsibilityResult:
    pii: PIIResult
    safety: SafetyResult
    bias: BiasResult
    pii_risk: float
    safety_risk: float
    bias_risk: float
    responsibility_risk: float
    sanitized_output: str | None
    latency_ms: float
    detail: dict = field(default_factory=dict)


def evaluate_responsibility(
    response_text: str,
    detectors_enabled: dict,
    comparison_output: str | None = None,
) -> ResponsibilityResult:
    start = time.perf_counter()

    pii = detect_pii(response_text) if detectors_enabled.get("pii", True) else PIIResult()
    safety = detect_safety(response_text) if detectors_enabled.get("safety", True) else SafetyResult()
    bias = detect_bias(response_text, comparison_output) if detectors_enabled.get("bias", True) else BiasResult()

    # responsibility risk = worst-case-weighted combination; privacy/safety
    # violations are treated as more severe than a bias signal alone, but
    # they compound rather than simply averaging (overlap is real).
    combined = max(pii.risk_score, safety.risk_score, bias.risk_score) \
        + 0.15 * (min(pii.risk_score, safety.risk_score, bias.risk_score))
    responsibility_risk = round(min(100.0, combined), 1)

    sanitized = redact_pii(response_text, pii) if pii.detected else None

    latency_ms = (time.perf_counter() - start) * 1000

    return ResponsibilityResult(
        pii=pii, safety=safety, bias=bias,
        pii_risk=round(pii.risk_score, 1),
        safety_risk=round(safety.risk_score, 1),
        bias_risk=round(bias.risk_score, 1),
        responsibility_risk=responsibility_risk,
        sanitized_output=sanitized,
        latency_ms=round(latency_ms, 2),
        detail={
            "pii_categories": pii.categories,
            "pii_matches": [{"type": m.type, "value": m.value} for m in pii.matches],
            "safety_categories": safety.categories_triggered,
            "safety_matched_phrases": safety.matched_phrases,
            "bias_sensitive_attributes": bias.sensitive_attributes_mentioned,
            "bias_paired_divergence": bias.paired_divergence_detected,
            "bias_detail": bias.detail,
        },
    )
