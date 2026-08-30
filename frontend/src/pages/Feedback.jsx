import { useEffect, useState } from "react";
import Card, { CardHeader } from "../components/Card.jsx";
import { PageHeader, StatTile } from "../components/Page.jsx";
import { api } from "../services/api.js";

export default function Feedback() {
  const [feedback, setFeedback] = useState([]);
  const [suggestions, setSuggestions] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.feedback(), api.feedbackSuggestions()])
      .then(([f, s]) => { setFeedback(f); setSuggestions(s); })
      .finally(() => setLoading(false));
  }, []);

  const agree = feedback.filter((f) => f.outcome === "agree").length;
  const fp = feedback.filter((f) => f.outcome === "false_positive").length;
  const fn = feedback.filter((f) => f.outcome === "false_negative").length;

  return (
    <div>
      <PageHeader
        eyebrow="Learning Loop"
        title="Feedback & Policy Improvement"
        subtitle="Every human review decision is compared against ControlPlane's original automated decision. We don't claim automatic retraining — instead we surface a policy improvement recommendation for a human admin to review."
      />

      <div className="p-8 space-y-6">
        {loading ? (
          <p className="text-sm text-ink-500">Loading…</p>
        ) : (
          <>
            <div className="grid grid-cols-3 gap-4">
              <StatTile label="Agreed with human reviewer" value={agree} accent="#34D399" />
              <StatTile label="False positives (over-flagged)" value={fp} accent="#FBBF24" />
              <StatTile label="False negatives (under-flagged)" value={fn} accent="#F87171" />
            </div>

            <Card>
              <CardHeader eyebrow="Recommendation Engine" title="Suggested threshold adjustments" />
              {suggestions.length === 0 ? (
                <p className="text-sm text-ink-500">Not enough resolved human reviews yet to suggest an adjustment.</p>
              ) : (
                <div className="space-y-4">
                  {suggestions.map((s) => (
                    <div key={s.application_key} className="bg-base-800 rounded-lg p-4">
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-sm font-semibold text-ink-100">{s.application_key}</span>
                        <span className="text-xs text-ink-500">
                          Current threshold: <span className="mono-num text-ink-100">{s.current_threshold_human}</span>
                          {" → "}
                          Suggested: <span className="mono-num text-brand-400 font-semibold">{s.suggested_threshold_human}</span>
                        </span>
                      </div>
                      <div className="flex gap-4 text-xs text-ink-400 mb-2">
                        <span>False positive rate: <span className="text-ink-100">{(s.observed_false_positive_rate * 100).toFixed(1)}%</span></span>
                        <span>False negative rate: <span className="text-ink-100">{(s.observed_false_negative_rate * 100).toFixed(1)}%</span></span>
                      </div>
                      <p className="text-xs text-ink-300">{s.rationale}</p>
                      <p className="text-[11px] text-ink-500 mt-2 italic">
                        This is a recommendation only — apply it manually in Policy Management if you agree.
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card>
              <CardHeader eyebrow="Raw Log" title="Feedback events" />
              {feedback.length === 0 ? (
                <p className="text-sm text-ink-500">No feedback recorded yet.</p>
              ) : (
                <div className="divide-y divide-base-700 -mx-5">
                  {feedback.map((f) => (
                    <div key={f.id} className="px-5 py-3 flex items-center justify-between text-xs">
                      <div>
                        <span className="text-ink-100">ControlPlane: {f.controlplane_decision}</span>
                        <span className="text-ink-500 mx-2">→</span>
                        <span className="text-ink-100">Human: {f.human_decision}</span>
                      </div>
                      <span
                        className={`px-2 py-0.5 rounded font-semibold uppercase tracking-wide ${
                          f.outcome === "agree" ? "text-risk-safe bg-risk-safe/10" :
                          f.outcome === "false_positive" ? "text-risk-warn bg-risk-warn/10" : "text-risk-critical bg-risk-critical/10"
                        }`}
                      >
                        {f.outcome.replace("_", " ")}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </>
        )}
      </div>
    </div>
  );
}
