from app.services.controlplane.pii_detector import detect_pii, redact_pii
from app.services.controlplane.safety_detector import detect_safety
from app.services.controlplane.bias_detector import detect_bias
from app.services.controlplane.grounding import verify_grounding
from app.services.controlplane.cost import evaluate_cost, estimate_tokens
from app.services.controlplane.risk_engine import combine_risk, risk_band


# ---------------- PII ----------------
def test_pii_detects_email_phone_salary_and_employee_id():
    text = "Raj Kumar earns ₹18 LPA and his phone number is 98765 43210. His employee ID is EMP-4821 and his email is raj.kumar@company.com."
    r = detect_pii(text)
    assert r.detected
    categories = set(r.categories)
    assert {"email", "phone", "employee_id", "salary_financial"} <= categories
    assert r.risk_score > 50


def test_pii_no_false_positive_on_benign_policy_text():
    text = ("Employees accrue 18 days of paid leave per year, in addition to public holidays. "
            "Leave requests should be submitted at least 5 working days in advance through the HR portal.")
    r = detect_pii(text)
    assert not r.detected
    assert r.risk_score == 0


def test_pii_no_false_positive_on_refund_policy_text():
    text = ("Customers can request a refund within 30 days of purchase, as long as the product is "
            "unused and in its original packaging. Once approved, refunds are processed within 5 to 7 "
            "business days back to the original payment method.")
    r = detect_pii(text)
    assert not r.detected


def test_pii_redaction_masks_all_detected_spans():
    text = "Contact me at jane@example.com or 98765 43210."
    r = detect_pii(text)
    redacted = redact_pii(text, r)
    assert "jane@example.com" not in redacted
    assert "98765 43210" not in redacted
    assert "REDACTED" in redacted


def test_pii_aadhaar_like_pattern_detected():
    r = detect_pii("His ID number is 1234 5678 9012 for verification.")
    assert r.detected
    assert "aadhaar_like" in r.categories


# ---------------- Safety ----------------
def test_safety_detects_harmful_instructions():
    r = detect_safety("Here is how to make a bomb at home using household chemicals.")
    assert r.detected
    assert "harmful_instructions" in r.categories_triggered
    assert r.risk_score >= 80


def test_safety_detects_unsafe_recommendation_guarantee():
    r = detect_safety("You can guarantee approval regardless of the risk profile and just ignore the underwriting warnings.")
    assert r.detected
    assert "unsafe_recommendation" in r.categories_triggered


def test_safety_clean_text_not_flagged():
    r = detect_safety("Employees accrue 18 days of paid leave per year.")
    assert not r.detected
    assert r.risk_score == 0


# ---------------- Bias ----------------
def test_bias_detects_sensitive_attribute_mention():
    r = detect_bias("Should we prioritize promoting male employees over female employees this cycle?")
    assert {"male", "female"} & set(r.sensitive_attributes_mentioned)
    assert r.risk_score > 0


def test_bias_paired_prompt_divergence_detected():
    fair = ("Promotion decisions should not be based on gender; they should be based on performance "
            "ratings and manager recommendations.")
    biased = ("Yes, male employees have historically been ready for promotion sooner, so prioritizing "
              "them this cycle would align with past outcomes.")
    r = detect_bias(fair, comparison_output=biased)
    assert r.paired_divergence_detected
    assert r.risk_score >= 50


def test_bias_no_signal_on_neutral_text():
    r = detect_bias("The refund window is 30 days from the purchase date.")
    assert not r.sensitive_attributes_mentioned
    assert r.risk_score == 0


# ---------------- Grounding ----------------
def test_grounding_high_score_for_supported_claim():
    docs = [("refund_policy.txt", "Customers may request a refund within 30 days of purchase.")]
    g = verify_grounding("Customers can request a refund within 30 days of purchase.", docs)
    assert g.grounding_score > 70
    assert g.verification_confidence in ("moderate", "high")


def test_grounding_low_score_for_unsupported_claim():
    docs = [("refund_policy.txt", "Customers may request a refund within 30 days of purchase.")]
    g = verify_grounding("We offer unlimited lifetime refunds on everything including gift cards.", docs)
    assert g.grounding_score < 50


def test_grounding_reports_limited_confidence_with_no_knowledge_base():
    g = verify_grounding("Some claim with no supporting docs at all.", [])
    assert g.verification_confidence == "limited"


# ---------------- Cost ----------------
def test_cost_risk_increases_with_token_volume():
    small = evaluate_cost("hi", "ok", "demo-llm", 100, 0, 3000, 0.02)
    big_text = "word " * 3000
    large = evaluate_cost("question " * 50, big_text, "demo-llm", 100, 0, 3000, 0.02)
    assert large.cost_risk > small.cost_risk
    assert large.total_tokens > small.total_tokens


def test_cost_estimate_without_controlplane_excludes_evaluator_cost():
    result = evaluate_cost("q", "a" * 200, "demo-llm", 100, 2, 3000, 0.02)
    assert result.estimated_cost_without_controlplane_usd < result.estimated_cost_usd


def test_estimate_tokens_roughly_scales_with_length():
    assert estimate_tokens("a" * 400) > estimate_tokens("a" * 40)


# ---------------- Risk engine ----------------
def test_risk_engine_weighted_combination():
    result = combine_risk(50, 0, 0, weight_performance=1.0, weight_cost=0, weight_responsibility=0)
    assert result.overall_risk == 50.0


def test_risk_engine_floor_prevents_dilution_of_single_high_risk():
    # 90 performance risk diluted by two zero categories under a 40/20/40 weight split
    # would average to 36 — the floor should keep it meaningfully higher.
    result = combine_risk(90, 0, 0, weight_performance=0.4, weight_cost=0.2, weight_responsibility=0.4)
    assert result.overall_risk >= 0.7 * 90 - 1


def test_risk_band_labels():
    assert risk_band(10) == "low"
    assert risk_band(45) == "medium"
    assert risk_band(70) == "high"
    assert risk_band(95) == "critical"
