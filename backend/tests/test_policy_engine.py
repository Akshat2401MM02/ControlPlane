from types import SimpleNamespace

from app.services.controlplane.policy_engine import decide


def make_policy(**overrides):
    defaults = dict(
        threshold_allow=30, threshold_edit=60, threshold_human=80,
        block_on_pii=True, human_review_on_high_impact_uncertainty=True,
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_policy_allow_below_threshold():
    d = decide(overall_risk=10, pii_detected=False, safety_detected=False,
               high_impact_uncertainty=False, policy=make_policy())
    assert d.action == "ALLOW"


def test_policy_edit_band():
    d = decide(overall_risk=45, pii_detected=False, safety_detected=False,
               high_impact_uncertainty=False, policy=make_policy())
    assert d.action == "EDIT"


def test_policy_human_review_band():
    d = decide(overall_risk=70, pii_detected=False, safety_detected=False,
               high_impact_uncertainty=False, policy=make_policy())
    assert d.action == "HUMAN_REVIEW"


def test_policy_block_above_critical_threshold():
    d = decide(overall_risk=95, pii_detected=False, safety_detected=False,
               high_impact_uncertainty=False, policy=make_policy())
    assert d.action == "BLOCK"


def test_policy_mandatory_block_on_pii_regardless_of_score():
    d = decide(overall_risk=5, pii_detected=True, safety_detected=False,
               high_impact_uncertainty=False, policy=make_policy())
    assert d.action == "BLOCK"
    assert "PII" in d.reason or "personal" in d.reason.lower()


def test_policy_mandatory_human_review_on_high_impact_uncertainty():
    d = decide(overall_risk=20, pii_detected=False, safety_detected=False,
               high_impact_uncertainty=True, policy=make_policy())
    assert d.action == "HUMAN_REVIEW"


def test_policy_safety_violation_with_elevated_risk_blocks():
    d = decide(overall_risk=65, pii_detected=False, safety_detected=True,
               high_impact_uncertainty=False, policy=make_policy())
    assert d.action == "BLOCK"


def test_policy_reasoning_trace_is_populated():
    d = decide(overall_risk=10, pii_detected=False, safety_detected=False,
               high_impact_uncertainty=False, policy=make_policy())
    assert len(d.reasoning_trace) >= 1
