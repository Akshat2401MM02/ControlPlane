from app.services.controlplane.feedback import classify_outcome, suggest_threshold_adjustment


def test_classify_outcome_agree():
    assert classify_outcome("BLOCK", "BLOCK") == "agree"


def test_classify_outcome_false_positive_when_human_less_restrictive():
    assert classify_outcome("HUMAN_REVIEW", "ALLOW") == "false_positive"
    assert classify_outcome("BLOCK", "ALLOW") == "false_positive"


def test_classify_outcome_false_negative_when_human_more_restrictive():
    assert classify_outcome("ALLOW", "BLOCK") == "false_negative"
    assert classify_outcome("EDIT", "HUMAN_REVIEW") == "false_negative"


def test_threshold_suggestion_raises_threshold_on_high_false_positive_rate():
    s = suggest_threshold_adjustment(
        application_key="customer_support", current_threshold_human=60,
        false_positive_rate=0.30, false_negative_rate=0.0, sample_size=25,
    )
    assert s.suggested_threshold_human > 60


def test_threshold_suggestion_lowers_threshold_on_high_false_negative_rate():
    s = suggest_threshold_adjustment(
        application_key="decision_support", current_threshold_human=65,
        false_positive_rate=0.0, false_negative_rate=0.25, sample_size=25,
    )
    assert s.suggested_threshold_human < 65


def test_threshold_suggestion_no_change_within_target_rates():
    s = suggest_threshold_adjustment(
        application_key="internal_assistant", current_threshold_human=70,
        false_positive_rate=0.05, false_negative_rate=0.02, sample_size=25,
    )
    assert s.suggested_threshold_human == 70


def test_threshold_suggestion_damped_for_small_sample_size():
    s = suggest_threshold_adjustment(
        application_key="decision_support", current_threshold_human=65,
        false_positive_rate=1.0, false_negative_rate=0.0, sample_size=1,
    )
    # one bad sample shouldn't swing the threshold by the full uncapped amount
    assert s.suggested_threshold_human < 65 + 40
