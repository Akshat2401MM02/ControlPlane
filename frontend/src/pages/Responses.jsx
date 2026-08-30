import { useEffect, useState } from "react";
import Card from "../components/Card.jsx";
import { PageHeader } from "../components/Page.jsx";
import DecisionBadge from "../components/DecisionBadge.jsx";
import RiskMeter from "../components/RiskMeter.jsx";
import { api } from "../services/api.js";

export default function Responses() {
  const [responses, setResponses] = useState([]);
  const [apps, setApps] = useState([]);
  const [appKey, setAppKey] = useState("");
  const [selected, setSelected] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => { api.applications().then(setApps).catch(() => {}); }, []);

  useEffect(() => {
    setLoading(true);
    api.responses(appKey ? { application_key: appKey } : {})
      .then(setResponses)
      .finally(() => setLoading(false));
  }, [appKey]);

  useEffect(() => {
    if (selected) api.responseDetail(selected).then(setDetail).catch(() => setDetail(null));
  }, [selected]);

  return (
    <div>
      <PageHeader
        eyebrow="History"
        title="Responses"
        subtitle="Every AI response that has passed through ControlPlane, with its full risk assessment."
        action={
          <select value={appKey} onChange={(e) => setAppKey(e.target.value)}
            className="bg-base-800 border border-base-600 rounded-lg px-3 py-2 text-sm text-ink-100 focus-ring">
            <option value="">All applications</option>
            {apps.map((a) => <option key={a.key} value={a.key}>{a.name}</option>)}
          </select>
        }
      />

      <div className="p-8 grid grid-cols-1 lg:grid-cols-5 gap-6">
        <div className="lg:col-span-3">
          <Card padded={false}>
            {loading ? (
              <div className="p-6 text-ink-500 text-sm">Loading…</div>
            ) : responses.length === 0 ? (
              <div className="p-6 text-ink-500 text-sm">No responses yet.</div>
            ) : (
              <div className="divide-y divide-base-700 max-h-[70vh] overflow-y-auto">
                {responses.map((r) => (
                  <button
                    key={r.id}
                    onClick={() => setSelected(r.id)}
                    className={`w-full text-left px-5 py-4 hover:bg-base-800 transition-colors ${selected === r.id ? "bg-base-800" : ""}`}
                  >
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="text-[10.5px] text-brand-400 uppercase tracking-widest font-semibold">
                        {r.application_key}
                      </span>
                      <span className="text-[10.5px] text-ink-500">{new Date(r.created_at).toLocaleString()}</span>
                    </div>
                    <p className="text-sm text-ink-100 truncate">{r.user_input}</p>
                    <p className="text-xs text-ink-500 truncate mt-0.5">{r.model_output}</p>
                  </button>
                ))}
              </div>
            )}
          </Card>
        </div>

        <div className="lg:col-span-2">
          {detail ? (
            <Card>
              <div className="flex items-center justify-between mb-4">
                <span className="text-xs text-ink-500 uppercase tracking-widest font-semibold">Risk analysis</span>
                {detail.decision && <DecisionBadge action={detail.decision.action} />}
              </div>
              {detail.risk_assessment ? (
                <div className="space-y-4">
                  <RiskMeter label="Performance" score={detail.risk_assessment.performance_risk} />
                  <RiskMeter label="Cost" score={detail.risk_assessment.cost_risk} />
                  <RiskMeter label="Responsibility" score={detail.risk_assessment.responsibility_risk} />
                  <div className="pt-3 border-t border-base-700">
                    <RiskMeter label="Overall" score={detail.risk_assessment.overall_risk} size="lg" />
                  </div>
                  {detail.decision && (
                    <p className="text-sm text-ink-300 bg-base-800 rounded-lg p-3">{detail.decision.reason}</p>
                  )}
                  <div className="text-xs text-ink-500 space-y-1 pt-2">
                    <div>Evaluation mode: <span className="text-ink-100">{detail.risk_assessment.evaluation_mode}</span></div>
                    <div>Policy version: <span className="text-ink-100">{detail.risk_assessment.policy_version}</span></div>
                    <div>Latency: <span className="text-ink-100">{detail.risk_assessment.total_latency_ms.toFixed(0)} ms</span></div>
                  </div>
                </div>
              ) : (
                <p className="text-sm text-ink-500">No risk assessment recorded.</p>
              )}
            </Card>
          ) : (
            <Card>
              <p className="text-sm text-ink-500">Select a response to see its full risk analysis.</p>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
