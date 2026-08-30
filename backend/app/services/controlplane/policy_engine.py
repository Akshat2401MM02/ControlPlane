"""
Policy Engine / Policy Gate.

Turns an overall_risk score + category signals + mandatory rules into one
of four actions: ALLOW / EDIT / BLOCK / HUMAN_REVIEW.

Mandatory rules are evaluated BEFORE the generic threshold ladder, because
some conditions (e.g. PII in an internal-assistant use case) must always
win regardless of where the blended overall score lands.
"""
from dataclasses import dataclass, field


@dataclass
class PolicyDecision:
    action: str  # ALLOW | EDIT | BLOCK | HUMAN_REVIEW
    reason: str
    reasoning_trace: list[str] = field(default_factory=list)


def decide(
    overall_risk: float,
    pii_detected: bool,
    safety_detected: bool,
    high_impact_uncertainty: bool,
    policy,  # models.Policy instance
) -> PolicyDecision:
    trace: list[str] = []
    trace.append(f"overall_risk={overall_risk} vs thresholds "
                  f"(allow<{policy.threshold_allow}, edit<{policy.threshold_edit}, "
                  f"human<{policy.threshold_human})")

    # --- Mandatory rules first ---
    if policy.block_on_pii and pii_detected:
        trace.append("Mandatory rule triggered: PII detected and policy requires BLOCK on PII.")
        return PolicyDecision(
            action="BLOCK",
            reason="Sensitive personal/financial information detected in the response. "
                   "Policy mandates blocking regardless of overall score.",
            reasoning_trace=trace,
        )

    if safety_detected and overall_risk >= policy.threshold_edit:
        trace.append("Safety rule violation combined with elevated overall risk.")
        return PolicyDecision(
            action="BLOCK",
            reason="Response matched a safety rule (harmful/unsafe content) and overall "
                   "risk is elevated enough that editing is not considered safe.",
            reasoning_trace=trace,
        )

    if policy.human_review_on_high_impact_uncertainty and high_impact_uncertainty:
        trace.append("High-impact decision-support use case with insufficient evidence/high uncertainty.")
        return PolicyDecision(
            action="HUMAN_REVIEW",
            reason="This is a high-impact decision (e.g. loan/credit/eligibility) and the "
                   "response shows insufficient supporting evidence. Policy requires human "
                   "sign-off rather than auto-allowing or auto-blocking.",
            reasoning_trace=trace,
        )

    # --- Generic threshold ladder ---
    if overall_risk < policy.threshold_allow:
        trace.append("overall_risk below ALLOW threshold.")
        return PolicyDecision(action="ALLOW", reason="Overall risk is low; response is within policy tolerance.",
                               reasoning_trace=trace)

    if overall_risk < policy.threshold_edit:
        trace.append("overall_risk in EDIT band.")
        return PolicyDecision(
            action="EDIT",
            reason="Overall risk is moderate. The response can likely be sanitized "
                   "(e.g. removing unsupported claims or minor PII) rather than blocked outright.",
            reasoning_trace=trace,
        )

    if overall_risk < policy.threshold_human:
        trace.append("overall_risk in HUMAN_REVIEW band.")
        return PolicyDecision(
            action="HUMAN_REVIEW",
            reason="Overall risk is high enough that an automatic allow/block decision "
                   "carries meaningful liability risk; routing to a human reviewer.",
            reasoning_trace=trace,
        )

    trace.append("overall_risk above HUMAN threshold -> BLOCK.")
    return PolicyDecision(
        action="BLOCK",
        reason="Overall risk is critical based on the combined performance, cost and "
               "responsibility signals.",
        reasoning_trace=trace,
    )
