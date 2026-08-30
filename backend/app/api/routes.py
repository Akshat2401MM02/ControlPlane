import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database.db import get_db
from app.database import bootstrap as bs
from app.models import models as m
from app.schemas import schemas as s
from app.services import pipeline
from app.services.controlplane import demo_mode, feedback as feedback_engine
from app.services.controlplane.cost import EVALUATOR_CALL_COST_USD
from app.config import settings

router = APIRouter(prefix="/api")


# ---------------------------------------------------------------- meta
@router.get("/health")
def health():
    return {"status": "ok", "demo_mode": settings.DEMO_MODE, "live_mode_available": settings.LIVE_MODE_AVAILABLE}


@router.get("/applications", response_model=list[s.ApplicationOut])
def list_applications(db: Session = Depends(get_db)):
    return db.query(m.Application).all()


@router.get("/demo-scenarios")
def list_demo_scenarios():
    return demo_mode.list_scenarios()


# ---------------------------------------------------------------- check
def _resolve_app_and_policy(db: Session, application_key: str):
    application = bs.get_application(db, application_key)
    if not application:
        raise HTTPException(404, f"Unknown application_key '{application_key}'")
    policy = bs.get_active_policy(db, application.id)
    if not policy:
        raise HTTPException(500, f"No active policy configured for '{application_key}'")
    return application, policy


@router.post("/check", response_model=s.CheckResponse)
async def check(req: s.CheckRequest, db: Session = Depends(get_db)):
    application, policy = _resolve_app_and_policy(db, req.application_key)
    knowledge_docs = bs.get_all_knowledge_docs(db)

    ai_response, risk_assessment, decision, human_review = await pipeline.process_response(
        db=db, application=application, policy=policy,
        user_input=req.user_input, model_output=req.model_output,
        model_name=req.model_name or "demo-llm",
        knowledge_docs=knowledge_docs,
        mode="LIVE" if not settings.DEMO_MODE else "DEMO",
        scenario_tag=req.scenario_tag,
        comparison_output=req.comparison_output,
    )
    return _build_check_response(ai_response, risk_assessment, decision, human_review)


@router.post("/generate-and-check", response_model=s.CheckResponse)
async def generate_and_check(req: s.GenerateAndCheckRequest, db: Session = Depends(get_db)):
    application, policy = _resolve_app_and_policy(db, req.application_key)
    knowledge_docs = bs.get_all_knowledge_docs(db)

    if req.scenario_key:
        try:
            scenario = demo_mode.get_scenario(req.scenario_key)
        except KeyError as e:
            raise HTTPException(404, str(e))
        user_input = scenario["user_input"]
        model_output = scenario["model_output"]
        scenario_tag = scenario.get("scenario_tag")
        comparison_output = scenario.get("comparison_output")
        model_name = "demo-llm"
    elif req.user_input:
        # Free-form input in Demo Mode: we don't have a real model to call,
        # so we deterministically echo a grounded-style response when we can
        # find a matching knowledge passage, otherwise a generic fallback.
        # This keeps the app fully functional without external API keys.
        user_input = req.user_input
        model_output = _demo_fallback_answer(user_input, knowledge_docs)
        scenario_tag = "freeform"
        comparison_output = None
        model_name = "demo-llm"
    else:
        raise HTTPException(400, "Provide either scenario_key or user_input")

    ai_response, risk_assessment, decision, human_review = await pipeline.process_response(
        db=db, application=application, policy=policy,
        user_input=user_input, model_output=model_output,
        model_name=model_name, knowledge_docs=knowledge_docs,
        mode="DEMO", scenario_tag=scenario_tag, comparison_output=comparison_output,
    )
    return _build_check_response(ai_response, risk_assessment, decision, human_review)


def _demo_fallback_answer(user_input: str, knowledge_docs) -> str:
    from app.services.controlplane.grounding import _tokens, split_passages
    q_tokens = _tokens(user_input)
    best = (None, 0.0)
    for fname, content in knowledge_docs:
        for passage in split_passages(content):
            score = len(q_tokens & _tokens(passage)) / max(1, len(q_tokens))
            if score > best[1]:
                best = (passage, score)
    if best[0] and best[1] > 0.15:
        return best[0]
    return ("I don't have enough grounded information to answer that confidently in demo mode. "
            "In Live Mode this would be routed to the underlying model API.")


def _build_check_response(ai_response, risk_assessment, decision, human_review) -> s.CheckResponse:
    return s.CheckResponse(
        response=s.ResponseOut.model_validate(ai_response),
        risk_assessment=s.RiskAssessmentOut.model_validate(risk_assessment),
        decision=s.DecisionOut.model_validate(decision),
        human_review_id=human_review.id if human_review else None,
        baseline_comparison=s.BaselineComparison(
            **pipeline.build_baseline_comparison(ai_response, risk_assessment, decision)
        ),
    )


# ---------------------------------------------------------------- responses
@router.get("/responses", response_model=list[s.ResponseOut])
def list_responses(application_key: str | None = None, limit: int = 100, db: Session = Depends(get_db)):
    q = db.query(m.AIResponse)
    if application_key:
        q = q.filter(m.AIResponse.application_key == application_key)
    return q.order_by(m.AIResponse.created_at.desc()).limit(limit).all()


@router.get("/responses/{response_id}")
def get_response(response_id: str, db: Session = Depends(get_db)):
    resp = db.query(m.AIResponse).filter(m.AIResponse.id == response_id).first()
    if not resp:
        raise HTTPException(404, "Response not found")
    ra = resp.risk_assessment
    decision = ra.decision if ra else None
    return {
        "response": s.ResponseOut.model_validate(resp),
        "risk_assessment": s.RiskAssessmentOut.model_validate(ra) if ra else None,
        "decision": s.DecisionOut.model_validate(decision) if decision else None,
        "human_review": _review_out(decision.human_review) if decision and decision.human_review else None,
    }


@router.get("/risk/{response_id}", response_model=s.RiskAssessmentOut)
def get_risk(response_id: str, db: Session = Depends(get_db)):
    resp = db.query(m.AIResponse).filter(m.AIResponse.id == response_id).first()
    if not resp or not resp.risk_assessment:
        raise HTTPException(404, "Risk assessment not found")
    return resp.risk_assessment


# ---------------------------------------------------------------- policies
@router.get("/policies", response_model=list[s.PolicyOut])
def list_policies(db: Session = Depends(get_db)):
    return db.query(m.Policy).filter(m.Policy.is_active == True).all()  # noqa: E712


@router.put("/policies/{policy_id}", response_model=s.PolicyOut)
def update_policy(policy_id: str, update: s.PolicyUpdate, db: Session = Depends(get_db)):
    policy = db.query(m.Policy).filter(m.Policy.id == policy_id).first()
    if not policy:
        raise HTTPException(404, "Policy not found")
    data = update.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(policy, k, v)
    # bump version, e.g. v1.0 -> v1.1
    try:
        prefix, num = policy.version.rsplit(".", 1)
        policy.version = f"{prefix}.{int(num) + 1}"
    except Exception:
        policy.version = policy.version + ".1"
    policy.modified_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(policy)
    return policy


@router.post("/policies", response_model=s.PolicyOut)
def create_policy(application_key: str, db: Session = Depends(get_db)):
    application = bs.get_application(db, application_key)
    if not application:
        raise HTTPException(404, "Unknown application_key")
    # deactivate current active policy, clone it forward as a new version
    current = bs.get_active_policy(db, application.id)
    if not current:
        raise HTTPException(400, "No base policy to clone")
    current.is_active = False
    new_version = f"v{float(current.version.lstrip('v')) + 0.1:.1f}"
    new_policy = m.Policy(
        application_id=application.id, version=new_version, is_active=True,
        weight_performance=current.weight_performance, weight_cost=current.weight_cost,
        weight_responsibility=current.weight_responsibility,
        threshold_allow=current.threshold_allow, threshold_edit=current.threshold_edit,
        threshold_human=current.threshold_human, block_on_pii=current.block_on_pii,
        human_review_on_high_impact_uncertainty=current.human_review_on_high_impact_uncertainty,
        latency_budget_ms=current.latency_budget_ms, cost_budget_usd=current.cost_budget_usd,
        detectors_enabled=current.detectors_enabled,
    )
    db.add(new_policy)
    db.commit()
    db.refresh(new_policy)
    return new_policy


# ---------------------------------------------------------------- reviews
def _review_out(review: m.HumanReview) -> dict:
    decision = review.decision
    ra = decision.risk_assessment if decision else None
    resp = ra.ai_response if ra else None
    return {
        "id": review.id,
        "status": review.status,
        "human_decision": review.human_decision,
        "reviewer_name": review.reviewer_name,
        "review_notes": review.review_notes,
        "edited_output": review.edited_output,
        "created_at": review.created_at,
        "reviewed_at": review.reviewed_at,
        "decision": {"action": decision.action, "reason": decision.reason} if decision else None,
        "risk_assessment": s.RiskAssessmentOut.model_validate(ra).model_dump() if ra else None,
        "response": s.ResponseOut.model_validate(resp).model_dump() if resp else None,
    }


@router.get("/reviews")
def list_reviews(status: str | None = None, db: Session = Depends(get_db)):
    q = db.query(m.HumanReview)
    if status:
        q = q.filter(m.HumanReview.status == status)
    reviews = q.order_by(m.HumanReview.created_at.desc()).all()
    return [_review_out(r) for r in reviews]


def _act_on_review(db: Session, review_id: str, action: str, req: s.ReviewActionRequest):
    review = db.query(m.HumanReview).filter(m.HumanReview.id == review_id).first()
    if not review:
        raise HTTPException(404, "Review not found")
    if review.status != "pending":
        raise HTTPException(400, f"Review already {review.status}")

    human_decision_map = {"approve": "ALLOW", "reject": "BLOCK", "edit": "EDIT"}
    human_decision = human_decision_map[action]

    review.status = {"approve": "approved", "reject": "rejected", "edit": "edited"}[action]
    review.reviewer_name = req.reviewer_name
    review.review_notes = req.notes
    review.human_decision = human_decision
    review.edited_output = req.edited_output
    review.reviewed_at = datetime.now(timezone.utc)

    decision = review.decision
    outcome = feedback_engine.classify_outcome(decision.action, human_decision)
    review.is_false_positive = outcome == "false_positive"
    review.is_false_negative = outcome == "false_negative"

    ra = decision.risk_assessment
    application = db.query(m.Application).join(m.Policy, m.Policy.application_id == m.Application.id) \
        .filter(m.Policy.id == ra.policy_id).first()

    db.add(m.Feedback(
        human_review_id=review.id,
        application_id=application.id if application else None,
        controlplane_decision=decision.action,
        human_decision=human_decision,
        outcome=outcome,
        notes=req.notes,
    ))

    db.add(m.AuditLog(
        ai_response_id=ra.ai_response_id, application_key=application.key if application else None,
        model_name=ra.ai_response.model_name if ra.ai_response else None,
        performance_score=ra.performance_risk, cost_score=ra.cost_risk,
        responsibility_score=ra.responsibility_risk, overall_score=ra.overall_risk,
        policy_version=ra.policy_version, decision=human_decision,
        reason=f"Human review ({action}): {req.notes or 'no notes'}",
        human_override=True,
    ))

    db.commit()
    db.refresh(review)
    return _review_out(review)


@router.post("/reviews/{review_id}/approve")
def approve_review(review_id: str, req: s.ReviewActionRequest, db: Session = Depends(get_db)):
    return _act_on_review(db, review_id, "approve", req)


@router.post("/reviews/{review_id}/reject")
def reject_review(review_id: str, req: s.ReviewActionRequest, db: Session = Depends(get_db)):
    return _act_on_review(db, review_id, "reject", req)


@router.post("/reviews/{review_id}/edit")
def edit_review(review_id: str, req: s.ReviewActionRequest, db: Session = Depends(get_db)):
    return _act_on_review(db, review_id, "edit", req)


# ---------------------------------------------------------------- audit logs
@router.get("/audit-logs")
def list_audit_logs(
    application_key: str | None = None, decision: str | None = None,
    limit: int = 200, db: Session = Depends(get_db),
):
    q = db.query(m.AuditLog)
    if application_key:
        q = q.filter(m.AuditLog.application_key == application_key)
    if decision:
        q = q.filter(m.AuditLog.decision == decision)
    logs = q.order_by(m.AuditLog.created_at.desc()).limit(limit).all()
    return logs


# ---------------------------------------------------------------- knowledge base
@router.get("/knowledge")
def list_knowledge(db: Session = Depends(get_db)):
    docs = db.query(m.KnowledgeDocument).all()
    return [{"id": d.id, "filename": d.filename, "uploaded_at": d.uploaded_at,
             "size_chars": len(d.content)} for d in docs]


@router.post("/knowledge/upload")
async def upload_knowledge(file: UploadFile = File(...), db: Session = Depends(get_db)):
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    raw = await file.read()
    if len(raw) > max_bytes:
        raise HTTPException(413, f"File exceeds {settings.MAX_UPLOAD_MB}MB limit")

    if not (file.filename.endswith(".txt") or file.filename.endswith(".pdf")):
        raise HTTPException(400, "Only .txt and .pdf files are supported")

    if file.filename.endswith(".pdf"):
        try:
            import pdfplumber
            import io
            text_parts = []
            with pdfplumber.open(io.BytesIO(raw)) as pdf:
                for page in pdf.pages:
                    text_parts.append(page.extract_text() or "")
            content = "\n\n".join(text_parts)
        except Exception as e:
            raise HTTPException(400, f"Could not parse PDF: {e}")
    else:
        content = raw.decode("utf-8", errors="ignore")

    if not content.strip():
        raise HTTPException(400, "No extractable text content found in file")

    doc = m.KnowledgeDocument(filename=file.filename, content=content)
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return {"id": doc.id, "filename": doc.filename, "size_chars": len(doc.content)}


@router.get("/knowledge/{doc_id}")
def get_knowledge_doc(doc_id: str, db: Session = Depends(get_db)):
    doc = db.query(m.KnowledgeDocument).filter(m.KnowledgeDocument.id == doc_id).first()
    if not doc:
        raise HTTPException(404, "Document not found")
    return {"id": doc.id, "filename": doc.filename, "content": doc.content, "uploaded_at": doc.uploaded_at}


@router.delete("/knowledge/{doc_id}")
def delete_knowledge_doc(doc_id: str, db: Session = Depends(get_db)):
    doc = db.query(m.KnowledgeDocument).filter(m.KnowledgeDocument.id == doc_id).first()
    if not doc:
        raise HTTPException(404, "Document not found")
    db.delete(doc)
    db.commit()
    return {"deleted": True, "id": doc_id}


# ---------------------------------------------------------------- feedback
@router.get("/feedback")
def list_feedback(application_key: str | None = None, db: Session = Depends(get_db)):
    q = db.query(m.Feedback)
    if application_key:
        app = bs.get_application(db, application_key)
        if app:
            q = q.filter(m.Feedback.application_id == app.id)
    return q.order_by(m.Feedback.created_at.desc()).all()


@router.get("/feedback/suggestions")
def feedback_suggestions(db: Session = Depends(get_db)):
    """Compute FP/FN rates per application and suggest a threshold_human adjustment."""
    suggestions = []
    for application in db.query(m.Application).all():
        rows = db.query(m.Feedback).filter(m.Feedback.application_id == application.id).all()
        if not rows:
            continue
        n = len(rows)
        fp = sum(1 for r in rows if r.outcome == "false_positive")
        fn = sum(1 for r in rows if r.outcome == "false_negative")
        policy = bs.get_active_policy(db, application.id)
        suggestion = feedback_engine.suggest_threshold_adjustment(
            application_key=application.key,
            current_threshold_human=policy.threshold_human,
            false_positive_rate=fp / n, false_negative_rate=fn / n, sample_size=n,
        )
        suggestions.append(suggestion.__dict__)
    return suggestions


# ---------------------------------------------------------------- dashboard / metrics
@router.get("/dashboard", response_model=s.DashboardMetrics)
def dashboard(application_key: str | None = None, db: Session = Depends(get_db)):
    q = db.query(m.AIResponse)
    if application_key:
        q = q.filter(m.AIResponse.application_key == application_key)
    responses = q.all()
    total = len(responses)

    if total == 0:
        return s.DashboardMetrics(
            total_responses=0, safe=0, edited=0, blocked=0, human_review=0,
            average_risk=0, average_latency_ms=0, estimated_cost_total_usd=0,
            estimated_cost_saved_usd=0, false_positive_rate=0, false_negative_rate=0,
            fast_path_pct=0, deep_eval_pct=0, human_reviews_avoided=0,
            confidently_wrong_caught=0, confidently_wrong_rate=0,
        )

    decisions_count = {"ALLOW": 0, "EDIT": 0, "BLOCK": 0, "HUMAN_REVIEW": 0}
    risks, latencies, cost_with, cost_without = [], [], [], []
    fast_count, deep_count = 0, 0

    for r in responses:
        ra = r.risk_assessment
        if not ra:
            continue
        d = ra.decision
        if d and d.action in decisions_count:
            decisions_count[d.action] += 1
        risks.append(ra.overall_risk)
        latencies.append(ra.total_latency_ms)
        cost_with.append(ra.estimated_cost_usd)
        cost_without.append(ra.estimated_cost_without_controlplane_usd)
        if ra.evaluation_mode == "FAST+DEEP":
            deep_count += 1
        else:
            fast_count += 1

    reviews = db.query(m.HumanReview).filter(m.HumanReview.status != "pending").all()
    fp = sum(1 for rv in reviews if rv.is_false_positive)
    fn = sum(1 for rv in reviews if rv.is_false_negative)
    reviewed_n = max(1, len(reviews))

    # Business-value framing (brief section 34): the savings that matter here
    # are from the ADAPTIVE architecture — not running expensive deep
    # evaluation (grounding + bias LLM-as-judge calls) on every response.
    # For each fast-pathed response we avoid ~2 deep-evaluator calls that a
    # "deep-eval-everything" baseline would have incurred.
    avoided_deep_calls = fast_count * 2
    estimated_cost_saved = round(avoided_deep_calls * EVALUATOR_CALL_COST_USD, 4)

    # The core Round 2 narrative metric: how many responses a naive,
    # unchecked AI pipeline would have shipped to the user with no warning
    # (anything ControlPlane didn't ALLOW outright).
    confidently_wrong_caught = decisions_count["EDIT"] + decisions_count["BLOCK"] + decisions_count["HUMAN_REVIEW"]

    return s.DashboardMetrics(
        total_responses=total,
        safe=decisions_count["ALLOW"],
        edited=decisions_count["EDIT"],
        blocked=decisions_count["BLOCK"],
        human_review=decisions_count["HUMAN_REVIEW"],
        average_risk=round(sum(risks) / len(risks), 1) if risks else 0,
        average_latency_ms=round(sum(latencies) / len(latencies), 1) if latencies else 0,
        estimated_cost_total_usd=round(sum(cost_with), 4),
        estimated_cost_saved_usd=estimated_cost_saved,
        false_positive_rate=round(fp / reviewed_n, 3) if reviews else 0,
        false_negative_rate=round(fn / reviewed_n, 3) if reviews else 0,
        fast_path_pct=round(100 * fast_count / total, 1) if total else 0,
        deep_eval_pct=round(100 * deep_count / total, 1) if total else 0,
        human_reviews_avoided=fast_count,
        confidently_wrong_caught=confidently_wrong_caught,
        confidently_wrong_rate=round(100 * confidently_wrong_caught / total, 1) if total else 0,
    )


@router.get("/metrics")
def metrics(db: Session = Depends(get_db)):
    """Time-series style metrics for charts (risk over time, cost over time, decision distribution)."""
    responses = db.query(m.AIResponse).order_by(m.AIResponse.created_at.asc()).all()
    series = []
    for r in responses:
        ra = r.risk_assessment
        if not ra:
            continue
        series.append({
            "id": r.id,
            "created_at": r.created_at,
            "application_key": r.application_key,
            "overall_risk": ra.overall_risk,
            "performance_risk": ra.performance_risk,
            "cost_risk": ra.cost_risk,
            "responsibility_risk": ra.responsibility_risk,
            "decision": ra.decision.action if ra.decision else None,
            "estimated_cost_usd": ra.estimated_cost_usd,
            "estimated_cost_without_controlplane_usd": ra.estimated_cost_without_controlplane_usd,
            "latency_ms": ra.total_latency_ms,
            "evaluation_mode": ra.evaluation_mode,
        })
    return series
