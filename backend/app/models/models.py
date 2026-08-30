import uuid
from datetime import datetime, timezone

# pyrefly: ignore [missing-import]
from sqlalchemy import (
    Column, String, Float, Integer, Boolean, DateTime, ForeignKey, Text, JSON
)
# pyrefly: ignore [missing-import]
from sqlalchemy.orm import relationship

from app.database.db import Base


def gen_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=gen_uuid)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    role = Column(String, default="reviewer")  # admin | reviewer | viewer
    created_at = Column(DateTime, default=utc_now)


class Application(Base):
    """An AI use case wired into ControlPlane (e.g. Customer Support Assistant)."""
    __tablename__ = "applications"
    id = Column(String, primary_key=True, default=gen_uuid)
    key = Column(String, unique=True, nullable=False)  # e.g. "customer_support"
    name = Column(String, nullable=False)
    description = Column(Text)
    risk_tolerance = Column(String, default="medium")  # low | medium | high | very_high
    created_at = Column(DateTime, default=utc_now)

    policies = relationship("Policy", back_populates="application")


class Policy(Base):
    __tablename__ = "policies"
    id = Column(String, primary_key=True, default=gen_uuid)
    application_id = Column(String, ForeignKey("applications.id"), nullable=False)
    version = Column(String, nullable=False)  # "v1.4"
    is_active = Column(Boolean, default=True)

    # Weights (must sum to ~1.0)
    weight_performance = Column(Float, default=0.4)
    weight_cost = Column(Float, default=0.2)
    weight_responsibility = Column(Float, default=0.4)

    # Thresholds on overall_risk (0-100)
    threshold_allow = Column(Float, default=30)
    threshold_edit = Column(Float, default=60)
    threshold_human = Column(Float, default=80)
    # above threshold_human -> BLOCK

    # Mandatory rules
    block_on_pii = Column(Boolean, default=True)
    human_review_on_high_impact_uncertainty = Column(Boolean, default=True)
    latency_budget_ms = Column(Integer, default=3000)
    cost_budget_usd = Column(Float, default=0.05)

    # Detector toggles
    detectors_enabled = Column(JSON, default=lambda: {
        "pii": True, "safety": True, "bias": True, "grounding": True
    })

    # Regulatory context (illustrative — real-world complexity: regulations
    # vary by geography/industry and evolve, so this is policy-configurable
    # rather than hardcoded into detector logic).
    jurisdiction = Column(String, default="Not specified")

    notes = Column(Text, default="")
    created_at = Column(DateTime, default=utc_now)
    modified_at = Column(DateTime, default=utc_now)

    application = relationship("Application", back_populates="policies")


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"
    id = Column(String, primary_key=True, default=gen_uuid)
    filename = Column(String, nullable=False)
    application_key = Column(String, nullable=True)
    content = Column(Text, nullable=False)
    uploaded_at = Column(DateTime, default=utc_now)


class AIResponse(Base):
    """A single AI application turn that passed through ControlPlane."""
    __tablename__ = "ai_responses"
    id = Column(String, primary_key=True, default=gen_uuid)
    application_id = Column(String, ForeignKey("applications.id"), nullable=False)
    application_key = Column(String)
    user_input = Column(Text, nullable=False)
    model_output = Column(Text, nullable=False)
    sanitized_output = Column(Text, nullable=True)
    model_name = Column(String, default="demo-llm")
    mode = Column(String, default="DEMO")  # DEMO | LIVE
    scenario_tag = Column(String, nullable=True)  # safe|hallucination|pii|bias|high_cost|unsafe|high_impact

    input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    generation_latency_ms = Column(Float, default=0)

    created_at = Column(DateTime, default=utc_now)

    risk_assessment = relationship("RiskAssessment", back_populates="ai_response", uselist=False)


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    id = Column(String, primary_key=True, default=gen_uuid)
    ai_response_id = Column(String, ForeignKey("ai_responses.id"), nullable=False)
    policy_id = Column(String, ForeignKey("policies.id"), nullable=False)
    policy_version = Column(String)

    performance_risk = Column(Float, default=0)
    cost_risk = Column(Float, default=0)
    responsibility_risk = Column(Float, default=0)
    overall_risk = Column(Float, default=0)

    grounding_score = Column(Float, nullable=True)
    verification_confidence = Column(String, default="limited")  # limited | moderate | high

    pii_risk = Column(Float, default=0)
    safety_risk = Column(Float, default=0)
    bias_risk = Column(Float, default=0)

    evaluation_mode = Column(String, default="FAST")  # FAST | FAST+DEEP
    total_latency_ms = Column(Float, default=0)
    checks_json = Column(JSON, default=dict)  # detailed per-check breakdown incl. evidence

    estimated_cost_usd = Column(Float, default=0)
    estimated_cost_without_controlplane_usd = Column(Float, default=0)

    created_at = Column(DateTime, default=utc_now)

    ai_response = relationship("AIResponse", back_populates="risk_assessment")
    risk_checks = relationship("RiskCheck", back_populates="risk_assessment")
    decision = relationship("Decision", back_populates="risk_assessment", uselist=False)


class RiskCheck(Base):
    """Individual check executed in the parallel risk-check stage."""
    __tablename__ = "risk_checks"
    id = Column(String, primary_key=True, default=gen_uuid)
    risk_assessment_id = Column(String, ForeignKey("risk_assessments.id"), nullable=False)
    category = Column(String, nullable=False)  # performance|cost|responsibility
    name = Column(String, nullable=False)       # e.g. "pii_detector", "grounding_check"
    score = Column(Float, default=0)
    passed = Column(Boolean, default=True)
    latency_ms = Column(Float, default=0)
    detail = Column(JSON, default=dict)

    risk_assessment = relationship("RiskAssessment", back_populates="risk_checks")


class Decision(Base):
    __tablename__ = "decisions"
    id = Column(String, primary_key=True, default=gen_uuid)
    risk_assessment_id = Column(String, ForeignKey("risk_assessments.id"), nullable=False)
    action = Column(String, nullable=False)  # ALLOW | EDIT | BLOCK | HUMAN_REVIEW
    reason = Column(Text, nullable=False)
    reasoning_trace = Column(JSON, default=list)
    created_at = Column(DateTime, default=utc_now)

    risk_assessment = relationship("RiskAssessment", back_populates="decision")
    human_review = relationship("HumanReview", back_populates="decision", uselist=False)


class HumanReview(Base):
    __tablename__ = "human_reviews"
    id = Column(String, primary_key=True, default=gen_uuid)
    decision_id = Column(String, ForeignKey("decisions.id"), nullable=False)
    status = Column(String, default="pending")  # pending | approved | rejected | edited
    reviewer_id = Column(String, nullable=True)
    reviewer_name = Column(String, nullable=True)
    human_decision = Column(String, nullable=True)  # ALLOW | BLOCK | EDIT
    edited_output = Column(Text, nullable=True)
    review_notes = Column(Text, nullable=True)
    is_false_positive = Column(Boolean, nullable=True)
    is_false_negative = Column(Boolean, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    decision = relationship("Decision", back_populates="human_review")


class Feedback(Base):
    __tablename__ = "feedback"
    id = Column(String, primary_key=True, default=gen_uuid)
    human_review_id = Column(String, ForeignKey("human_reviews.id"), nullable=True)
    application_id = Column(String, ForeignKey("applications.id"), nullable=True)
    controlplane_decision = Column(String)
    human_decision = Column(String)
    outcome = Column(String)  # agree | false_positive | false_negative
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(String, primary_key=True, default=gen_uuid)
    ai_response_id = Column(String, ForeignKey("ai_responses.id"), nullable=True)
    application_key = Column(String)
    model_name = Column(String)
    performance_score = Column(Float)
    cost_score = Column(Float)
    responsibility_score = Column(Float)
    overall_score = Column(Float)
    policy_version = Column(String)
    decision = Column(String)
    reason = Column(Text)
    human_override = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utc_now)
