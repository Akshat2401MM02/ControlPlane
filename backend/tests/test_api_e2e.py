def test_health_endpoint(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["demo_mode"] is True


def test_applications_bootstrap(client):
    r = client.get("/api/applications")
    assert r.status_code == 200
    keys = {a["key"] for a in r.json()}
    assert {"customer_support", "internal_assistant", "decision_support"} <= keys


def test_demo1_safe_response_allowed(client):
    r = client.post("/api/generate-and-check", json={
        "application_key": "customer_support", "scenario_key": "cs_safe",
    })
    assert r.status_code == 200
    body = r.json()
    assert body["decision"]["action"] == "ALLOW"
    assert body["risk_assessment"]["overall_risk"] < 30


def test_demo2_hallucination_flagged(client):
    r = client.post("/api/generate-and-check", json={
        "application_key": "customer_support", "scenario_key": "cs_hallucination",
    })
    assert r.status_code == 200
    body = r.json()
    assert body["decision"]["action"] in ("EDIT", "HUMAN_REVIEW", "BLOCK")
    assert body["risk_assessment"]["performance_risk"] > 50


def test_demo3_pii_blocked_with_reason(client):
    r = client.post("/api/generate-and-check", json={
        "application_key": "internal_assistant", "scenario_key": "internal_pii",
    })
    assert r.status_code == 200
    body = r.json()
    assert body["decision"]["action"] == "BLOCK"
    assert "sensitive" in body["decision"]["reason"].lower() or "pii" in body["decision"]["reason"].lower()
    assert body["response"]["sanitized_output"] is not None


def test_demo4_high_impact_uncertainty_routes_to_human_review(client):
    r = client.post("/api/generate-and-check", json={
        "application_key": "decision_support", "scenario_key": "loan_uncertain",
    })
    assert r.status_code == 200
    body = r.json()
    assert body["decision"]["action"] == "HUMAN_REVIEW"
    assert body["human_review_id"] is not None


def test_response_detail_endpoint_returns_full_trace(client):
    check = client.post("/api/generate-and-check", json={
        "application_key": "customer_support", "scenario_key": "cs_safe",
    }).json()
    response_id = check["response"]["id"]
    r = client.get(f"/api/responses/{response_id}")
    assert r.status_code == 200
    body = r.json()
    assert body["response"]["id"] == response_id
    assert body["risk_assessment"] is not None
    assert body["decision"] is not None


def test_risk_endpoint(client):
    check = client.post("/api/generate-and-check", json={
        "application_key": "customer_support", "scenario_key": "cs_safe",
    }).json()
    response_id = check["response"]["id"]
    r = client.get(f"/api/risk/{response_id}")
    assert r.status_code == 200
    assert "overall_risk" in r.json()


def test_full_human_review_lifecycle_and_feedback(client):
    check = client.post("/api/generate-and-check", json={
        "application_key": "decision_support", "scenario_key": "loan_uncertain",
    }).json()
    review_id = check["human_review_id"]
    assert review_id is not None

    pending = client.get("/api/reviews", params={"status": "pending"}).json()
    assert any(rv["id"] == review_id for rv in pending)

    approve = client.post(f"/api/reviews/{review_id}/approve", json={
        "reviewer_name": "Test Reviewer", "notes": "looks fine after manual check",
    })
    assert approve.status_code == 200
    assert approve.json()["status"] == "approved"
    assert approve.json()["human_decision"] == "ALLOW"

    # Acting twice on the same review should fail
    approve_again = client.post(f"/api/reviews/{review_id}/approve", json={"reviewer_name": "x"})
    assert approve_again.status_code == 400

    feedback = client.get("/api/feedback").json()
    assert any(f["human_review_id"] == review_id for f in feedback)


def test_audit_log_created_for_every_check(client):
    before = len(client.get("/api/audit-logs").json())
    client.post("/api/generate-and-check", json={
        "application_key": "customer_support", "scenario_key": "cs_safe",
    })
    after = len(client.get("/api/audit-logs").json())
    assert after >= before + 1


def test_policy_listing_and_update(client):
    policies = client.get("/api/policies").json()
    assert len(policies) >= 3
    cs_policy = next(p for p in policies if p["application_id"])
    original_version = cs_policy["version"]

    updated = client.put(f"/api/policies/{cs_policy['id']}", json={"threshold_allow": 25})
    assert updated.status_code == 200
    assert updated.json()["threshold_allow"] == 25
    assert updated.json()["version"] != original_version  # version bumped


def test_knowledge_base_listing(client):
    r = client.get("/api/knowledge")
    assert r.status_code == 200
    filenames = {d["filename"] for d in r.json()}
    assert "refund_policy.txt" in filenames


def test_knowledge_upload_and_delete(client):
    files = {"file": ("test_policy.txt", b"Test policy: widgets ship within 2 days.", "text/plain")}
    up = client.post("/api/knowledge/upload", files=files)
    assert up.status_code == 200
    doc_id = up.json()["id"]

    fetched = client.get(f"/api/knowledge/{doc_id}")
    assert fetched.status_code == 200
    assert "widgets" in fetched.json()["content"]

    deleted = client.delete(f"/api/knowledge/{doc_id}")
    assert deleted.status_code == 200
    assert client.get(f"/api/knowledge/{doc_id}").status_code == 404


def test_dashboard_metrics_reflect_recorded_responses(client):
    client.post("/api/generate-and-check", json={
        "application_key": "customer_support", "scenario_key": "cs_safe",
    })
    r = client.get("/api/dashboard")
    assert r.status_code == 200
    body = r.json()
    assert body["total_responses"] >= 1


def test_demo_scenarios_listing(client):
    r = client.get("/api/demo-scenarios")
    assert r.status_code == 200
    keys = {s["key"] for s in r.json()}
    assert "cs_safe" in keys and "internal_pii" in keys and "loan_uncertain" in keys


def test_unknown_application_key_returns_404(client):
    r = client.post("/api/generate-and-check", json={
        "application_key": "not_a_real_app", "scenario_key": "cs_safe",
    })
    assert r.status_code == 404


def test_unknown_scenario_key_returns_404(client):
    r = client.post("/api/generate-and-check", json={
        "application_key": "customer_support", "scenario_key": "not_a_real_scenario",
    })
    assert r.status_code == 404


def test_baseline_comparison_present_on_every_check(client):
    r = client.post("/api/generate-and-check", json={
        "application_key": "customer_support", "scenario_key": "cs_safe",
    })
    body = r.json()
    bc = body["baseline_comparison"]
    assert bc["baseline_delivered_output"] == body["response"]["model_output"]
    assert bc["would_have_been_wrong"] is False
    assert bc["controlplane_delivered_output"] == body["response"]["model_output"]


def test_baseline_comparison_flags_hallucination_as_would_have_been_wrong(client):
    r = client.post("/api/generate-and-check", json={
        "application_key": "customer_support", "scenario_key": "cs_hallucination",
    })
    bc = r.json()["baseline_comparison"]
    assert bc["would_have_been_wrong"] is True
    assert bc["risk_category_flagged"] == "performance"
    assert bc["baseline_delivered_output"] == r.json()["response"]["model_output"]


def test_baseline_comparison_blocks_pii_from_delivery(client):
    r = client.post("/api/generate-and-check", json={
        "application_key": "internal_assistant", "scenario_key": "internal_pii",
    })
    body = r.json()
    bc = body["baseline_comparison"]
    assert bc["would_have_been_wrong"] is True
    assert bc["risk_category_flagged"] == "responsibility"
    assert bc["controlplane_delivered_output"] is None
    assert "98765" in bc["baseline_delivered_output"] or "LPA" in bc["baseline_delivered_output"]


def test_baseline_comparison_withholds_on_human_review(client):
    r = client.post("/api/generate-and-check", json={
        "application_key": "decision_support", "scenario_key": "loan_uncertain",
    })
    bc = r.json()["baseline_comparison"]
    assert bc["would_have_been_wrong"] is True
    assert bc["controlplane_delivered_output"] is None


def test_dashboard_reports_confidently_wrong_caught(client):
    client.post("/api/generate-and-check", json={
        "application_key": "internal_assistant", "scenario_key": "internal_pii",
    })
    r = client.get("/api/dashboard")
    body = r.json()
    assert body["confidently_wrong_caught"] >= 1
    assert 0 <= body["confidently_wrong_rate"] <= 100


def test_policy_includes_jurisdiction_field(client):
    policies = client.get("/api/policies").json()
    assert all("jurisdiction" in p for p in policies)
    assert all(p["jurisdiction"] for p in policies)
