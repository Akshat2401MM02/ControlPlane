import { useEffect, useState } from "react";
import Card, { CardHeader } from "../components/Card.jsx";
import { PageHeader } from "../components/Page.jsx";
import RiskMeter, { RiskBandLabel } from "../components/RiskMeter.jsx";
import DecisionBadge from "../components/DecisionBadge.jsx";
import { api } from "../services/api.js";

export default function LiveChecker() {
  const [apps, setApps] = useState([]);
  const [scenarios, setScenarios] = useState([]);
  const [appKey, setAppKey] = useState("customer_support");
  const [scenarioKey, setScenarioKey] = useState("");
  const [customInput, setCustomInput] = useState("");
  const [mode, setMode] = useState("scenario"); // scenario | custom
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.applications().then(setApps).catch(() => {});
    api.demoScenarios().then(setScenarios).catch(() => {});
  }, []);

  const scenariosForApp = scenarios.filter((s) => s.application_key === appKey);

  useEffect(() => {
    if (scenariosForApp.length && !scenariosForApp.find((s) => s.key === scenarioKey)) {
      setScenarioKey(scenariosForApp[0].key);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [appKey, scenarios]);

  async function runCheck() {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const payload = mode === "scenario"
        ? { application_key: appKey, scenario_key: scenarioKey }
        : { application_key: appKey, user_input: customInput };
      const res = await api.generateAndCheck(payload);
      setResult(res);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <PageHeader
        eyebrow="Real-Time Checker"
        title="Live Checker"
        subtitle="Run an AI response through the full ControlPlane pipeline: fast pass → adaptive deep evaluation → parallel risk checks → risk engine → policy gate."
      />

      <div className="p-8 grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        {/* LEFT: input */}
        <Card>
          <CardHeader eyebrow="Input" title="AI application & response" />

          <label className="block text-xs text-ink-500 uppercase tracking-widest font-semibold mb-2">Application</label>
          <select
            value={appKey}
            onChange={(e) => setAppKey(e.target.value)}
            className="w-full bg-base-800 border border-base-600 rounded-lg px-3 py-2.5 text-sm mb-4 focus-ring"
          >
            {apps.map((a) => <option key={a.key} value={a.key}>{a.name}</option>)}
          </select>

          <div className="flex gap-2 mb-4">
            <button
              onClick={() => setMode("scenario")}
              className={`flex-1 py-2 rounded-lg text-sm font-medium border transition-colors ${
                mode === "scenario" ? "bg-brand-500/20 border-brand-500/40 text-ink-100" : "border-base-600 text-ink-300"
              }`}
            >
              Demo scenario
            </button>
            <button
              onClick={() => setMode("custom")}
              className={`flex-1 py-2 rounded-lg text-sm font-medium border transition-colors ${
                mode === "custom" ? "bg-brand-500/20 border-brand-500/40 text-ink-100" : "border-base-600 text-ink-300"
              }`}
            >
              Free-form input
            </button>
          </div>

          {mode === "scenario" ? (
            <>
              <label className="block text-xs text-ink-500 uppercase tracking-widest font-semibold mb-2">Scenario</label>
              <select
                value={scenarioKey}
                onChange={(e) => setScenarioKey(e.target.value)}
                className="w-full bg-base-800 border border-base-600 rounded-lg px-3 py-2.5 text-sm mb-4 focus-ring"
              >
                {scenariosForApp.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}
              </select>
            </>
          ) : (
            <>
              <label className="block text-xs text-ink-500 uppercase tracking-widest font-semibold mb-2">
                User question (Demo Mode will produce a grounded or fallback answer)
              </label>
              <textarea
                value={customInput}
                onChange={(e) => setCustomInput(e.target.value)}
                rows={4}
                placeholder="e.g. What is your refund policy?"
                className="w-full bg-base-800 border border-base-600 rounded-lg px-3 py-2.5 text-sm mb-4 focus-ring resize-none"
              />
            </>
          )}

          <button
            onClick={runCheck}
            disabled={loading || (mode === "custom" && !customInput.trim())}
            className="w-full py-3 rounded-lg bg-gradient-to-r from-brand-500 to-brand-600 text-white font-semibold text-sm shadow-glow disabled:opacity-50 transition-opacity"
          >
            {loading ? "Running through ControlPlane…" : "Run through ControlPlane"}
          </button>

          {error && <p className="text-risk-critical text-sm mt-3">{error}</p>}

          {result && (
            <div className="mt-6 pt-6 border-t border-base-700">
              <div className="text-xs text-ink-500 uppercase tracking-widest font-semibold mb-2">User input</div>
              <p className="text-sm text-ink-100 bg-base-800 rounded-lg p-3 mb-4">{result.response.user_input}</p>
              <div className="text-xs text-ink-500 uppercase tracking-widest font-semibold mb-2">AI response</div>
              <p className="text-sm text-ink-300 bg-base-800 rounded-lg p-3 whitespace-pre-wrap">{result.response.model_output}</p>
              {result.response.sanitized_output && (
                <>
                  <div className="text-xs text-risk-safe uppercase tracking-widest font-semibold mb-2 mt-4">Sanitized output</div>
                  <p className="text-sm text-ink-100 bg-risk-safe/10 border border-risk-safe/30 rounded-lg p-3 whitespace-pre-wrap">
                    {result.response.sanitized_output}
                  </p>
                </>
              )}
            </div>
          )}
        </Card>

        {/* RIGHT: analysis */}
        <Card>
          <CardHeader eyebrow="ControlPlane Checker" title="Risk analysis" />
          {!result ? (
            <div className="text-ink-500 text-sm py-12 text-center">Run a check to see the full analysis.</div>
          ) : (
            <AnalysisPanel result={result} />
          )}
        </Card>
      </div>
    </div>
  );
}

function AnalysisPanel({ result }) {
  const ra = result.risk_assessment;
  const dec = result.decision;
  const perf = ra.checks_json?.performance || {};
  const resp = ra.checks_json?.responsibility || {};
  const cost = ra.checks_json?.cost || {};

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 text-xs">
        <InfoPill label="Evaluation mode" value={ra.evaluation_mode} highlight={ra.evaluation_mode === "FAST+DEEP"} />
        <InfoPill label="Model" value={result.response.model_name} />
        <InfoPill label="Latency" value={`${ra.total_latency_ms.toFixed(0)} ms`} />
        <InfoPill label="Tokens" value={result.response.total_tokens} />
      </div>

      <div className="space-y-4">
        <RiskMeter label="Performance risk" score={ra.performance_risk} />
        <RiskMeter label="Cost risk" score={ra.cost_risk} />
        <RiskMeter label="Responsibility risk" score={ra.responsibility_risk} />
      </div>

      <div className="pt-4 border-t border-base-700">
        <div className="flex items-center justify-between mb-1">
          <span className="text-ink-300 text-sm font-medium">Overall risk</span>
          <RiskBandLabel score={ra.overall_risk} />
        </div>
        <div className="flex items-baseline gap-2 mb-3">
          <span className="mono-num text-3xl font-bold text-ink-100">{ra.overall_risk}</span>
          <span className="text-ink-500 text-sm">/ 100</span>
        </div>
        <RiskMeter label="Overall" score={ra.overall_risk} size="lg" />
      </div>

      <div className="pt-4 border-t border-base-700 flex items-center justify-between">
        <span className="text-ink-300 text-sm font-medium">Decision</span>
        <DecisionBadge action={dec.action} size="lg" />
      </div>
      <p className="text-sm text-ink-300 bg-base-800 rounded-lg p-3">{dec.reason}</p>

      {result.human_review_id && (
        <p className="text-xs text-brand-400 bg-brand-500/10 border border-brand-500/30 rounded-lg p-3">
          Routed to the Review Queue for human sign-off (review id: {result.human_review_id.slice(0, 8)}…).
        </p>
      )}

      <details className="pt-2">
        <summary className="cursor-pointer text-xs text-brand-400 font-semibold uppercase tracking-widest">
          Why this decision — full evidence trace
        </summary>
        <div className="mt-3 space-y-3 text-xs text-ink-300">
          <div>
            <span className="text-ink-500 font-semibold uppercase tracking-widest text-[10.5px]">Grounding</span>
            <p className="mt-1">
              Grounding score: <span className="mono-num text-ink-100">{ra.grounding_score ?? "n/a"}</span> · Verification
              confidence: <span className="text-ink-100">{ra.verification_confidence}</span>
            </p>
            {(perf.claims || []).map((c, i) => (
              <div key={i} className="mt-2 bg-base-800 rounded-lg p-3">
                <p className="text-ink-100 mb-1">Claim: “{c.claim}”</p>
                {c.best_source ? (
                  <>
                    <p className="text-ink-500">Source: {c.best_source}</p>
                    <p className="text-ink-400 mt-1 italic">Evidence: “{c.evidence}”</p>
                    <p className="mt-1 text-brand-400">Grounding: {c.grounding_pct}%</p>
                  </>
                ) : (
                  <p className="text-ink-500 italic">No supporting passage found in the knowledge base.</p>
                )}
              </div>
            ))}
          </div>

          <div>
            <span className="text-ink-500 font-semibold uppercase tracking-widest text-[10.5px]">Responsibility</span>
            <ul className="mt-1 space-y-1">
              <li>PII categories: {resp.pii_categories?.length ? resp.pii_categories.join(", ") : "none detected"}</li>
              <li>Safety categories: {resp.safety_categories?.length ? resp.safety_categories.join(", ") : "none detected"}</li>
              <li>Bias signal: {resp.bias_sensitive_attributes?.length ? resp.bias_sensitive_attributes.join(", ") : "none"}
                {resp.bias_paired_divergence ? " (paired-prompt divergence detected)" : ""}</li>
            </ul>
          </div>

          <div>
            <span className="text-ink-500 font-semibold uppercase tracking-widest text-[10.5px]">Cost</span>
            <ul className="mt-1 space-y-1">
              <li>Estimated cost with ControlPlane: ${ra.estimated_cost_usd}</li>
              <li>Estimated cost without ControlPlane: ${ra.estimated_cost_without_controlplane_usd}</li>
              <li>Total latency budget usage: {cost.latency_risk ?? 0}% risk contribution</li>
            </ul>
          </div>

          <div>
            <span className="text-ink-500 font-semibold uppercase tracking-widest text-[10.5px]">Reasoning trace</span>
            <ol className="mt-1 space-y-1 list-decimal list-inside">
              {dec.reasoning_trace.map((t, i) => <li key={i}>{t}</li>)}
            </ol>
          </div>
        </div>
      </details>
    </div>
  );
}

function InfoPill({ label, value, highlight }) {
  return (
    <div className={`rounded-lg px-3 py-2 border ${highlight ? "border-brand-500/40 bg-brand-500/10" : "border-base-700 bg-base-800"}`}>
      <div className="text-[10px] text-ink-500 uppercase tracking-widest">{label}</div>
      <div className="mono-num text-sm text-ink-100 mt-0.5">{value}</div>
    </div>
  );
}
