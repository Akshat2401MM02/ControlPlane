"""
Glue layer: runs the ControlPlane checker and persists every artifact
(AIResponse, RiskAssessment, RiskCheck rows, Decision, AuditLog, and a
HumanReview row when the decision requires one).
"""
import time
from sqlalchemy.orm import Session

from app.models import models as m
from app.services.controlplane.checker import run_checker
from app.services.controlplane import demo_mode
from app.config import settings


async def process_response(
    db: Session,
    application: m.Application,
    policy: m.Policy,
    user_input: str,
    model_output: str,
    model_name: str,
    knowledge_docs: list[tuple[str, str]],
    mode: str = "DEMO",
    scenario_tag: str | None = None,
    comparison_output: str | None = None,
    generation_latency_ms: float | None = None,
) -> tuple[m.AIResponse, m.RiskAssessment, m.Decision, m.HumanReview | None]:

    if generation_latency_ms is None:
        # Demo mode: simulate a plausible generation latency deterministically
        # based on output length so numbers are stable and reproducible.
        generation_latency_ms = round(80 + min(len(model_output), 2000) * 0.15, 2)

    result = await run_checker(
        user_input=user_input,
        model_output=model_output,
        model_name=model_name,
        generation_latency_ms=generation_latency_ms,
        policy=policy,
        knowledge_docs=knowledge_docs,
        comparison_output=comparison_output,
    )

    # For EDIT decisions with no PII involved (e.g. hallucination-driven),
    # build a claim-level grounded edit so the persisted response reflects
    # a genuine correction, not a pass-through of the unverified text.
    sanitized_output = result.sanitized_output
    if result.action == "EDIT" and not sanitized_output:
        claims = result.per_check_detail.get("performance", {}).get("claims") or []
        sanitized_output = build_grounded_edit(claims)

    ai_response = m.AIResponse(
        application_id=application.id,
        application_key=application.key,
        user_input=user_input,
        model_output=model_output,
        sanitized_output=sanitized_output,
        model_name=model_name,
        mode=mode,
        scenario_tag=scenario_tag,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        total_tokens=result.total_tokens,
        generation_latency_ms=generation_latency_ms,
    )
    db.add(ai_response)
    db.flush()

    risk_assessment = m.RiskAssessment(
        ai_response_id=ai_response.id,
        policy_id=policy.id,
        policy_version=policy.version,
        performance_risk=result.performance_risk,
        cost_risk=result.cost_risk,
        responsibility_risk=result.responsibility_risk,
        overall_risk=result.overall_risk,
        grounding_score=result.grounding_score,
        verification_confidence=result.verification_confidence,
        pii_risk=result.pii_risk,
        safety_risk=result.safety_risk,
        bias_risk=result.bias_risk,
        evaluation_mode=result.evaluation_mode,
        total_latency_ms=result.total_latency_ms,
        checks_json=result.per_check_detail,
        estimated_cost_usd=result.estimated_cost_usd,
        estimated_cost_without_controlplane_usd=result.estimated_cost_without_controlplane_usd,
    )
    db.add(risk_assessment)
    db.flush()

    for category, name, score in [
        ("performance", "grounding_relevance", result.performance_risk),
        ("cost", "token_latency_budget", result.cost_risk),
        ("responsibility", "pii_safety_bias", result.responsibility_risk),
    ]:
        db.add(m.RiskCheck(
            risk_assessment_id=risk_assessment.id, category=category, name=name,
            score=score, passed=score < 60,
            latency_ms=result.per_check_latency.get(f"{category}_ms", 0),
            detail=result.per_check_detail.get(category, {}),
        ))

    decision = m.Decision(
        risk_assessment_id=risk_assessment.id,
        action=result.action,
        reason=result.reason,
        reasoning_trace=result.reasoning_trace,
    )
    db.add(decision)
    db.flush()

    human_review = None
    if result.action == "HUMAN_REVIEW":
        human_review = m.HumanReview(decision_id=decision.id, status="pending")
        db.add(human_review)
        db.flush()

    db.add(m.AuditLog(
        ai_response_id=ai_response.id,
        application_key=application.key,
        model_name=model_name,
        performance_score=result.performance_risk,
        cost_score=result.cost_risk,
        responsibility_score=result.responsibility_risk,
        overall_score=result.overall_risk,
        policy_version=policy.version,
        decision=result.action,
        reason=result.reason,
        human_override=False,
    ))

    db.commit()
    db.refresh(ai_response)
    db.refresh(risk_assessment)
    db.refresh(decision)
    if human_review:
        db.refresh(human_review)

    return ai_response, risk_assessment, decision, human_review


def build_grounded_edit(claims: list[dict], threshold: float = 40.0) -> str | None:
    """
    Reconstructs an edited response from per-claim grounding data already
    captured in the risk assessment (checks_json["performance"]["claims"]).
    Claims below the grounding threshold are replaced with either the
    closest verified knowledge-base passage (when one was found) or an
    explicit "could not verify" note — this is what makes the EDIT action
    a genuine correction rather than a relabeled pass-through of the same
    unverified text.
    """
    if not claims:
        return None
    parts = []
    for c in claims:
        if (c.get("grounding_pct") or 0) >= threshold:
            parts.append(c["claim"])
        elif c.get("best_source") and c.get("evidence"):
            parts.append(
                f'[Unverified claim removed — closest verified policy text from {c["best_source"]}: '
                f'\u201c{c["evidence"]}\u201d]'
            )
        else:
            parts.append("[Unverified claim removed — no supporting document found in the knowledge base]")
    return " ".join(parts)


def build_baseline_comparison(ai_response: m.AIResponse, risk_assessment: m.RiskAssessment, decision: m.Decision) -> dict:
    """
    The core Round 2 demo narrative: a naive, unchecked AI pipeline ships
    `model_output` straight to the user no matter what it contains. This
    reconstructs exactly what that baseline would have delivered, side by
    side with what ControlPlane actually delivers once the risk engine and
    policy gate have run — so the prototype can show, case by case, when
    ControlPlane caught something the baseline would have confidently
    gotten wrong.
    """
    action = decision.action
    would_have_been_wrong = action != "ALLOW"

    risk_category_flagged = None
    if would_have_been_wrong:
        scores = {
            "performance": risk_assessment.performance_risk,
            "cost": risk_assessment.cost_risk,
            "responsibility": risk_assessment.responsibility_risk,
        }
        risk_category_flagged = max(scores, key=scores.get)

    if action == "ALLOW":
        cp_output = ai_response.model_output
    elif action == "EDIT":
        cp_output = ai_response.sanitized_output or ai_response.model_output
    else:  # BLOCK or HUMAN_REVIEW — nothing is delivered automatically
        cp_output = None

    return {
        "baseline_label": "Baseline AI (no governance layer)",
        "baseline_delivered_output": ai_response.model_output,
        "controlplane_label": "ControlPlane.ai (policy-gated)",
        "controlplane_delivered_output": cp_output,
        "would_have_been_wrong": would_have_been_wrong,
        "risk_category_flagged": risk_category_flagged,
    }


def build_demo_response(scenario_key: str) -> dict:
    return demo_mode.get_scenario(scenario_key)
