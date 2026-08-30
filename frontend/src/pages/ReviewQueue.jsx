import { useEffect, useState } from "react";
import Card from "../components/Card.jsx";
import { PageHeader } from "../components/Page.jsx";
import DecisionBadge from "../components/DecisionBadge.jsx";
import RiskMeter from "../components/RiskMeter.jsx";
import { api } from "../services/api.js";

export default function ReviewQueue() {
  const [statusFilter, setStatusFilter] = useState("pending");
  const [reviews, setReviews] = useState([]);
  const [loading, setLoading] = useState(true);
  const [notes, setNotes] = useState({});
  const [busyId, setBusyId] = useState(null);
  const [reviewerName, setReviewerName] = useState("Demo Reviewer");

  function load() {
    setLoading(true);
    api.reviews(statusFilter ? { status: statusFilter } : {})
      .then(setReviews)
      .finally(() => setLoading(false));
  }

  useEffect(load, [statusFilter]);

  async function act(id, action) {
    setBusyId(id);
    try {
      const fn = { approve: api.approveReview, reject: api.rejectReview, edit: api.editReview }[action];
      await fn(id, { reviewer_name: reviewerName, notes: notes[id] || null });
      load();
    } catch (e) {
      alert(e.message);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div>
      <PageHeader
        eyebrow="Human-in-the-Loop"
        title="Review Queue"
        subtitle="Responses ControlPlane routed for human sign-off — high-impact, ambiguous, or high-risk cases where an automatic allow/block would carry too much liability."
        action={
          <div className="flex items-center gap-2">
            <input
              value={reviewerName}
              onChange={(e) => setReviewerName(e.target.value)}
              className="bg-base-800 border border-base-600 rounded-lg px-3 py-2 text-sm w-40 focus-ring"
              placeholder="Reviewer name"
            />
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}
              className="bg-base-800 border border-base-600 rounded-lg px-3 py-2 text-sm focus-ring">
              <option value="pending">Pending</option>
              <option value="approved">Approved</option>
              <option value="rejected">Rejected</option>
              <option value="edited">Edited</option>
              <option value="">All</option>
            </select>
          </div>
        }
      />

      <div className="p-8 space-y-4">
        {loading ? (
          <p className="text-ink-500 text-sm">Loading…</p>
        ) : reviews.length === 0 ? (
          <Card><p className="text-sm text-ink-500">No reviews in this state. Try running the "insufficient evidence" loan scenario in Live Checker to generate one.</p></Card>
        ) : (
          reviews.map((rv) => (
            <Card key={rv.id}>
              <div className="flex items-start justify-between gap-4 mb-4">
                <div>
                  <div className="text-[10.5px] text-brand-400 uppercase tracking-widest font-semibold mb-1">
                    {rv.response?.application_key} · {new Date(rv.created_at).toLocaleString()}
                  </div>
                  <p className="text-sm text-ink-100 mb-1">{rv.response?.user_input}</p>
                  <p className="text-xs text-ink-400">{rv.response?.model_output}</p>
                </div>
                <div className="flex flex-col items-end gap-2 shrink-0">
                  <DecisionBadge action={rv.decision?.action || "HUMAN_REVIEW"} />
                  <span className="text-[10.5px] text-ink-500 uppercase tracking-widest">{rv.status}</span>
                </div>
              </div>

              {rv.risk_assessment && (
                <div className="grid grid-cols-3 gap-4 mb-4">
                  <RiskMeter label="Performance" score={rv.risk_assessment.performance_risk} />
                  <RiskMeter label="Responsibility" score={rv.risk_assessment.responsibility_risk} />
                  <RiskMeter label="Overall" score={rv.risk_assessment.overall_risk} />
                </div>
              )}

              <p className="text-xs text-ink-300 bg-base-800 rounded-lg p-3 mb-4">{rv.decision?.reason}</p>

              {rv.status === "pending" ? (
                <div className="space-y-3">
                  <input
                    value={notes[rv.id] || ""}
                    onChange={(e) => setNotes({ ...notes, [rv.id]: e.target.value })}
                    placeholder="Review notes (optional)"
                    className="w-full bg-base-800 border border-base-600 rounded-lg px-3 py-2 text-sm focus-ring"
                  />
                  <div className="flex gap-2">
                    <button
                      disabled={busyId === rv.id}
                      onClick={() => act(rv.id, "approve")}
                      className="flex-1 py-2 rounded-lg bg-risk-safe/15 border border-risk-safe/40 text-risk-safe text-sm font-semibold hover:bg-risk-safe/25 transition-colors disabled:opacity-50"
                    >
                      Approve
                    </button>
                    <button
                      disabled={busyId === rv.id}
                      onClick={() => act(rv.id, "edit")}
                      className="flex-1 py-2 rounded-lg bg-risk-warn/15 border border-risk-warn/40 text-risk-warn text-sm font-semibold hover:bg-risk-warn/25 transition-colors disabled:opacity-50"
                    >
                      Edit
                    </button>
                    <button
                      disabled={busyId === rv.id}
                      onClick={() => act(rv.id, "reject")}
                      className="flex-1 py-2 rounded-lg bg-risk-critical/15 border border-risk-critical/40 text-risk-critical text-sm font-semibold hover:bg-risk-critical/25 transition-colors disabled:opacity-50"
                    >
                      Reject
                    </button>
                  </div>
                </div>
              ) : (
                <div className="text-xs text-ink-400 border-t border-base-700 pt-3">
                  <span className="text-ink-100">{rv.reviewer_name}</span> marked this <span className="text-ink-100">{rv.status}</span>
                  {rv.review_notes ? ` — “${rv.review_notes}”` : ""} on {new Date(rv.reviewed_at).toLocaleString()}
                </div>
              )}
            </Card>
          ))
        )}
      </div>
    </div>
  );
}
