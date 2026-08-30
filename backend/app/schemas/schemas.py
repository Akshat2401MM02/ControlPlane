from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class CheckRequest(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    application_key: str
    user_input: str
    model_output: str
    model_name: str | None = "demo-llm"
    comparison_output: str | None = None
    scenario_tag: str | None = None


class GenerateAndCheckRequest(BaseModel):
    application_key: str
    scenario_key: str | None = None   # pick a built-in demo scenario
    user_input: str | None = None      # or supply free-form input (Demo Mode will simulate)


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    key: str
    name: str
    description: str | None
    risk_tolerance: str


class PolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    application_id: str
    version: str
    is_active: bool
    weight_performance: float
    weight_cost: float
    weight_responsibility: float
    threshold_allow: float
    threshold_edit: float
    threshold_human: float
    block_on_pii: bool
    human_review_on_high_impact_uncertainty: bool
    latency_budget_ms: int
    cost_budget_usd: float
    detectors_enabled: dict
    jurisdiction: str
    notes: str | None
    modified_at: datetime


class PolicyUpdate(BaseModel):
    weight_performance: float | None = None
    weight_cost: float | None = None
    weight_responsibility: float | None = None
    threshold_allow: float | None = None
    threshold_edit: float | None = None
    threshold_human: float | None = None
    block_on_pii: bool | None = None
    human_review_on_high_impact_uncertainty: bool | None = None
    latency_budget_ms: int | None = None
    cost_budget_usd: float | None = None
    detectors_enabled: dict | None = None
    jurisdiction: str | None = None
    notes: str | None = None


class RiskCheckOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    category: str
    name: str
    score: float
    passed: bool
    latency_ms: float
    detail: dict


class ResponseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())
    id: str
    application_key: str
    user_input: str
    model_output: str
    sanitized_output: str | None
    model_name: str
    mode: str
    scenario_tag: str | None
    input_tokens: int
    output_tokens: int
    total_tokens: int
    generation_latency_ms: float
    created_at: datetime


class RiskAssessmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    policy_version: str
    performance_risk: float
    cost_risk: float
    responsibility_risk: float
    overall_risk: float
    grounding_score: float | None
    verification_confidence: str
    pii_risk: float
    safety_risk: float
    bias_risk: float
    evaluation_mode: str
    total_latency_ms: float
    estimated_cost_usd: float
    estimated_cost_without_controlplane_usd: float
    checks_json: dict


class DecisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    action: str
    reason: str
    reasoning_trace: list


class BaselineComparison(BaseModel):
    """
    The core Round 2 narrative: what a naive, unchecked AI pipeline would
    have confidently delivered to the user, versus what ControlPlane
    actually delivers once the checker/risk-engine/policy-gate pipeline
    runs. `would_have_been_wrong` is true whenever ControlPlane's action is
    anything other than ALLOW — i.e. a naive pipeline would have shipped a
    response with no warning that ControlPlane caught.
    """
    baseline_label: str
    baseline_delivered_output: str
    controlplane_label: str
    controlplane_delivered_output: str | None
    would_have_been_wrong: bool
    risk_category_flagged: str | None  # "performance" | "cost" | "responsibility" | None


class CheckResponse(BaseModel):
    response: ResponseOut
    risk_assessment: RiskAssessmentOut
    decision: DecisionOut
    human_review_id: str | None = None
    baseline_comparison: BaselineComparison


class ReviewActionRequest(BaseModel):
    reviewer_name: str = "Demo Reviewer"
    notes: str | None = None
    edited_output: str | None = None


class DashboardMetrics(BaseModel):
    total_responses: int
    safe: int
    edited: int
    blocked: int
    human_review: int
    average_risk: float
    average_latency_ms: float
    estimated_cost_total_usd: float
    estimated_cost_saved_usd: float
    false_positive_rate: float
    false_negative_rate: float
    fast_path_pct: float
    deep_eval_pct: float
    human_reviews_avoided: int
    confidently_wrong_caught: int
    confidently_wrong_rate: float
