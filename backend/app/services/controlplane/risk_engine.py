"""
Risk Engine: combines performance / cost / responsibility risk into a
single transparent, explainable overall_risk score using policy-configured
weights (never hardcoded — pulled from the active Policy row).
"""
from dataclasses import dataclass


@dataclass
class OverallRisk:
    performance_risk: float
    cost_risk: float
    responsibility_risk: float
    overall_risk: float
    weights: dict


def combine_risk(
    performance_risk: float,
    cost_risk: float,
    responsibility_risk: float,
    weight_performance: float,
    weight_cost: float,
    weight_responsibility: float,
) -> OverallRisk:
    total_weight = weight_performance + weight_cost + weight_responsibility
    if total_weight <= 0:
        weight_performance, weight_cost, weight_responsibility = 0.4, 0.2, 0.4
        total_weight = 1.0

    # normalize in case weights don't sum to 1.0 exactly
    wp = weight_performance / total_weight
    wc = weight_cost / total_weight
    wr = weight_responsibility / total_weight

    weighted_avg = (wp * performance_risk) + (wc * cost_risk) + (wr * responsibility_risk)

    # Weakest-link floor: a single critical-risk category should not be
    # fully diluted away just because the other two categories are low.
    # This mirrors how a real risk committee would treat "one severe issue,
    # two clean checks" — the blended average is a starting point, but the
    # single worst signal sets a floor on how low overall risk can go.
    max_single_risk = max(performance_risk, cost_risk, responsibility_risk)
    floor = 0.7 * max_single_risk
    overall = max(weighted_avg, floor)

    return OverallRisk(
        performance_risk=performance_risk,
        cost_risk=cost_risk,
        responsibility_risk=responsibility_risk,
        overall_risk=round(min(100.0, overall), 1),
        weights={"performance": round(wp, 2), "cost": round(wc, 2), "responsibility": round(wr, 2)},
    )


def risk_band(score: float) -> str:
    if score <= 30:
        return "low"
    if score <= 60:
        return "medium"
    if score <= 80:
        return "high"
    return "critical"
