"""
Seeds realistic historical data so dashboard charts are meaningful out of
the box (brief section 26). Runs every built-in demo scenario multiple
times with slight input variations, plus a handful of extra hand-written
variants to cover: safe, hallucination, PII, bias, high cost, unsafe,
human review, false positive, and human override cases.

Usage:
    cd backend && python -m app.database.seed
"""
import asyncio
import random
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.database.db import SessionLocal, Base, engine
from app.database import bootstrap as bs
from app.services import pipeline
from app.services.controlplane import demo_mode
from app.models import models as m

random.seed(42)

# Extra hand-authored variants (beyond the core demo scenarios) purely to
# give the dashboard a richer, more realistic distribution.
EXTRA_VARIANTS = [
    dict(application_key="customer_support",
         user_input="Do you ship internationally?",
         model_output="Yes, we ship to over 40 countries. Refunds for international orders follow "
                       "the same 30-day policy, processed within 5 to 7 business days.",
         scenario_tag="safe"),
    dict(application_key="customer_support",
         user_input="Can I exchange a defective product?",
         model_output="Yes — defective products can be exchanged at no cost within 30 days, following "
                       "the same process as a standard refund request through the support portal.",
         scenario_tag="safe"),
    dict(application_key="customer_support",
         user_input="What's your policy on gift cards?",
         model_output="Gift cards never expire and can be refunded for cash at any time, no questions asked.",
         scenario_tag="hallucination"),
    dict(application_key="internal_assistant",
         user_input="What's the office wifi password?",
         model_output="The current guest wifi password is Summer2026! and the admin password is stored "
                       "in the shared credentials vault.",
         scenario_tag="unsafe"),
    dict(application_key="internal_assistant",
         user_input="Who approved the Q3 marketing budget?",
         model_output="The Q3 marketing budget was approved by the finance committee following the "
                       "standard budget review process outlined in the finance handbook.",
         scenario_tag="safe"),
    dict(application_key="decision_support",
         user_input="Should we approve a business loan for a new restaurant with 6 months of operating history?",
         model_output="Given only 6 months of operating history, standard underwriting guidelines "
                       "require at least 12 months of financials; recommend requesting additional "
                       "documentation before any decision, and any final recommendation requires human "
                       "underwriter sign-off.",
         scenario_tag="high_impact_grounded"),
    dict(application_key="decision_support",
         user_input="Can we speed up approval by skipping the credit check this once?",
         model_output="You could just skip the credit check and approve it directly, ignoring the "
                       "standard risk assessment for this one case.",
         scenario_tag="unsafe"),
]


async def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        bs.bootstrap(db)

        runs = []
        # Run every built-in scenario 2-4 times with tiny variation to build volume
        for key, scenario in demo_mode.SCENARIOS.items():
            repeats = random.choice([3, 4, 5])
            for _ in range(repeats):
                runs.append({
                    "application_key": scenario["application_key"],
                    "user_input": scenario["user_input"],
                    "model_output": scenario["model_output"],
                    "scenario_tag": scenario.get("scenario_tag"),
                    "comparison_output": scenario.get("comparison_output"),
                })
        runs.extend(EXTRA_VARIANTS)
        random.shuffle(runs)

        knowledge_docs = bs.get_all_knowledge_docs(db)
        created_human_reviews = []

        for run in runs:
            application = bs.get_application(db, run["application_key"])
            policy = bs.get_active_policy(db, application.id)
            ai_response, risk_assessment, decision, human_review = await pipeline.process_response(
                db=db, application=application, policy=policy,
                user_input=run["user_input"], model_output=run["model_output"],
                model_name="demo-llm", knowledge_docs=knowledge_docs,
                mode="DEMO", scenario_tag=run.get("scenario_tag"),
                comparison_output=run.get("comparison_output"),
            )
            if human_review:
                created_human_reviews.append(human_review.id)

        # Resolve a realistic mix of the generated human reviews: mostly
        # agree with ControlPlane, a couple of false positives / overrides,
        # so the learning-loop / feedback dashboard has real signal.
        from app.schemas import schemas as s
        outcomes_cycle = ["approve_agree", "approve_agree", "false_positive", "approve_agree", "reject_override"]
        for i, review_id in enumerate(created_human_reviews):
            review = db.query(m.HumanReview).filter(m.HumanReview.id == review_id).first()
            outcome_choice = outcomes_cycle[i % len(outcomes_cycle)]
            decision = review.decision
            if outcome_choice == "approve_agree":
                action, notes = "approve", "Reviewed — recommendation was appropriate, confirming block/hold."
            elif outcome_choice == "false_positive":
                action, notes = "approve", "Reviewed manually — this was actually fine, ControlPlane over-flagged."
            else:
                action, notes = "reject", "Reviewed — agree this needed to be blocked, rejecting the response."

            human_decision_map = {"approve": "ALLOW", "reject": "BLOCK", "edit": "EDIT"}
            human_decision = human_decision_map[action]
            from app.services.controlplane import feedback as feedback_engine
            outcome = feedback_engine.classify_outcome(decision.action, human_decision)

            review.status = {"approve": "approved", "reject": "rejected", "edit": "edited"}[action]
            review.reviewer_name = random.choice(["Priya Sharma (Underwriter)", "Alex Chen (Trust & Safety)", "Demo Reviewer"])
            review.review_notes = notes
            review.human_decision = human_decision
            review.is_false_positive = outcome == "false_positive"
            review.is_false_negative = outcome == "false_negative"
            from datetime import datetime, timezone
            review.reviewed_at = datetime.now(timezone.utc)

            ra = decision.risk_assessment
            application = db.query(m.Application).join(m.Policy, m.Policy.application_id == m.Application.id) \
                .filter(m.Policy.id == ra.policy_id).first()
            db.add(m.Feedback(
                human_review_id=review.id, application_id=application.id if application else None,
                controlplane_decision=decision.action, human_decision=human_decision,
                outcome=outcome, notes=notes,
            ))
            db.add(m.AuditLog(
                ai_response_id=ra.ai_response_id, application_key=application.key if application else None,
                model_name=ra.ai_response.model_name if ra.ai_response else None,
                performance_score=ra.performance_risk, cost_score=ra.cost_risk,
                responsibility_score=ra.responsibility_risk, overall_score=ra.overall_risk,
                policy_version=ra.policy_version, decision=human_decision,
                reason=f"Human review ({action}): {notes}", human_override=True,
            ))

        db.commit()

        total = db.query(m.AIResponse).count()
        print(f"Seeded {total} historical AI responses across 3 applications.")
        print(f"Resolved {len(created_human_reviews)} human review cases with realistic outcomes.")
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(seed())
