"""
Learning Loop (prototype scope).

We do NOT claim automatic production model retraining. Instead:
  1. Every human review decision is compared against ControlPlane's
     original automated decision.
  2. We classify the outcome: agree / false_positive / false_negative.
     - false_positive: ControlPlane blocked/escalated but a human said the
       response was actually fine (ALLOW).
     - false_negative: ControlPlane allowed/edited but a human said it
       should have been blocked.
  3. We aggregate these into a false-positive / false-negative rate per
     application and surface a *suggested* threshold adjustment — an
     explicit recommendation for a human policy admin to review and
     apply, not an automatic change.
"""
from dataclasses import dataclass


def classify_outcome(controlplane_decision: str, human_decision: str) -> str:
    if human_decision is None:
        return "pending"
    if controlplane_decision == human_decision:
        return "agree"
    # ControlPlane was more restrictive than the human -> false positive
    restrictive_rank = {"ALLOW": 0, "EDIT": 1, "HUMAN_REVIEW": 2, "BLOCK": 3}
    cp_rank = restrictive_rank.get(controlplane_decision, 1)
    human_rank = restrictive_rank.get(human_decision, 1)
    if cp_rank > human_rank:
        return "false_positive"
    return "false_negative"


@dataclass
class ThresholdSuggestion:
    application_key: str
    current_threshold_human: float
    observed_false_positive_rate: float
    observed_false_negative_rate: float
    suggested_threshold_human: float
    rationale: str


def suggest_threshold_adjustment(
    application_key: str,
    current_threshold_human: float,
    false_positive_rate: float,  # 0-1
    false_negative_rate: float,  # 0-1
    sample_size: int,
) -> ThresholdSuggestion:
    """
    Simple, explainable heuristic:
      - High false-positive rate (over-flagging) -> raise the HUMAN_REVIEW
        threshold slightly, so fewer borderline-safe responses get escalated.
      - High false-negative rate (under-flagging) -> lower the threshold,
        so more borderline-risky responses get caught.
    Adjustment magnitude scales with how far off target (10%) the rate is,
    and is dampened when sample size is small to avoid overreacting to noise.
    """
    target_fp = 0.10
    target_fn = 0.05

    confidence = min(1.0, sample_size / 20)  # full confidence at 20+ reviewed samples

    delta = 0.0
    rationale_parts = []

    if false_positive_rate > target_fp:
        excess = false_positive_rate - target_fp
        delta += excess * 40 * confidence  # raise threshold -> fewer escalations
        rationale_parts.append(
            f"Observed false-positive rate ({false_positive_rate:.0%}) exceeds the "
            f"{target_fp:.0%} target, suggesting over-flagging / alert fatigue."
        )

    if false_negative_rate > target_fn:
        excess = false_negative_rate - target_fn
        delta -= excess * 60 * confidence  # lower threshold -> catch more risk
        rationale_parts.append(
            f"Observed false-negative rate ({false_negative_rate:.0%}) exceeds the "
            f"{target_fn:.0%} target, suggesting under-flagging / liability risk."
        )

    if not rationale_parts:
        rationale_parts.append("Observed error rates are within target range; no change suggested.")

    suggested = max(10.0, min(95.0, round(current_threshold_human + delta, 1)))

    return ThresholdSuggestion(
        application_key=application_key,
        current_threshold_human=current_threshold_human,
        observed_false_positive_rate=round(false_positive_rate, 3),
        observed_false_negative_rate=round(false_negative_rate, 3),
        suggested_threshold_human=suggested,
        rationale=" ".join(rationale_parts) +
                  (f" (confidence damped to {confidence:.0%} based on {sample_size} reviewed samples)"
                   if confidence < 1.0 else ""),
    )
