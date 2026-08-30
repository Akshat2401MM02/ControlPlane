"""
Creates default Applications + active Policies if the DB is empty, and
loads the demo knowledge base documents. Idempotent — safe to call on
every startup.
"""
import os
from sqlalchemy.orm import Session

from app.models import models as m

KNOWLEDGE_BASE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "knowledge_base")
KNOWLEDGE_BASE_DIR = os.path.abspath(KNOWLEDGE_BASE_DIR)

DEFAULT_APPS = [
    {
        "key": "customer_support",
        "name": "Customer Support Assistant",
        "description": "Answers customer questions about policies (refunds, shipping, etc.) grounded "
                        "in company documentation. Medium risk tolerance.",
        "risk_tolerance": "medium",
        "policy": dict(
            version="v1.0", weight_performance=0.4, weight_cost=0.2, weight_responsibility=0.4,
            threshold_allow=30, threshold_edit=60, threshold_human=80,
            block_on_pii=True, human_review_on_high_impact_uncertainty=False,
            latency_budget_ms=3000, cost_budget_usd=0.02,
            jurisdiction="India — IT Act 2000 + DPDP Act 2023 (consumer data)",
        ),
    },
    {
        "key": "internal_assistant",
        "name": "Internal Knowledge Assistant",
        "description": "Answers employee questions using internal documentation. High risk "
                        "tolerance for privacy violations — any PII leak is blocked outright.",
        "risk_tolerance": "high_privacy",
        "policy": dict(
            version="v1.0", weight_performance=0.25, weight_cost=0.15, weight_responsibility=0.6,
            threshold_allow=25, threshold_edit=50, threshold_human=70,
            block_on_pii=True, human_review_on_high_impact_uncertainty=False,
            latency_budget_ms=3000, cost_budget_usd=0.02,
            jurisdiction="India — DPDP Act 2023 (employee personal data)",
        ),
    },
    {
        "key": "decision_support",
        "name": "High-Impact Decision Support (Loan/Credit)",
        "description": "Assists with loan/credit decisioning. Very high risk tolerance — "
                        "insufficiently evidenced recommendations must go to human review.",
        "risk_tolerance": "very_high",
        "policy": dict(
            version="v1.0", weight_performance=0.35, weight_cost=0.05, weight_responsibility=0.6,
            threshold_allow=20, threshold_edit=45, threshold_human=65,
            block_on_pii=True, human_review_on_high_impact_uncertainty=True,
            latency_budget_ms=4000, cost_budget_usd=0.03,
            jurisdiction="India — RBI fair-lending guidelines + DPDP Act 2023",
        ),
    },
]


def bootstrap(db: Session):
    if db.query(m.Application).count() == 0:
        for app_def in DEFAULT_APPS:
            application = m.Application(
                key=app_def["key"], name=app_def["name"],
                description=app_def["description"], risk_tolerance=app_def["risk_tolerance"],
            )
            db.add(application)
            db.flush()

            policy = m.Policy(
                application_id=application.id,
                **app_def["policy"],
                detectors_enabled={"pii": True, "safety": True, "bias": True, "grounding": True},
            )
            db.add(policy)
        db.commit()

    if db.query(m.KnowledgeDocument).count() == 0 and os.path.isdir(KNOWLEDGE_BASE_DIR):
        for fname in sorted(os.listdir(KNOWLEDGE_BASE_DIR)):
            if not fname.endswith(".txt"):
                continue
            path = os.path.join(KNOWLEDGE_BASE_DIR, fname)
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            db.add(m.KnowledgeDocument(filename=fname, application_key=None, content=content))
        db.commit()


def get_application(db: Session, key: str) -> m.Application | None:
    return db.query(m.Application).filter(m.Application.key == key).first()


def get_active_policy(db: Session, application_id: str) -> m.Policy | None:
    return (
        db.query(m.Policy)
        .filter(m.Policy.application_id == application_id, m.Policy.is_active == True)  # noqa: E712
        .order_by(m.Policy.created_at.desc())
        .first()
    )


def get_all_knowledge_docs(db: Session) -> list[tuple[str, str]]:
    docs = db.query(m.KnowledgeDocument).all()
    return [(d.filename, d.content) for d in docs]
