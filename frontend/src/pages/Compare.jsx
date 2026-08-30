import { useEffect, useState } from "react";
import Card, { CardHeader } from "../components/Card.jsx";
import { PageHeader, StatTile } from "../components/Page.jsx";
import DecisionBadge from "../components/DecisionBadge.jsx";
import { api } from "../services/api.js";

export default function Compare() {
  const [apps, setApps] = useState([]);
  const [scenarios, setScenarios] = useState([]);
  const [appKey, setAppKey] = useState("customer_support");
  const [scenarioKey, setScenarioKey] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [metrics, setMetrics] = useState(null);

  useEffect(() => {
    api.applications().then(setApps).catch(() => {});
    api.demoScenarios().then(setScenarios).catch(() => {});
    api.dashboard().then(setMetrics).catch(() => {});
  }, []);

  const scenariosForApp = scenarios.filter((s) => s.application_key === appKey);

  useEffect(() => {
    if (scenariosForApp.length && !scenariosForApp.find((s) => s.key === scenarioKey)) {
      setScenarioKey(scenariosForApp[0].key);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [appKey, scenarios]);

  async function run() {
    setLoading(true);
    setResult(null);
    try {
      const res = await api.generateAndCheck({ application_key: appKey, scenario_key: scenarioKey });
      setResult(res);
      api.dashboard().then(setMetrics).catch(() => {});
    } catch (e) {
      alert(e.message);
    } finally {
      setLoading(false);
    }
  }

  const bc = result?.baseline_comparison;

  return (
    <div>
      <PageHeader
        eyebrow="The Core Problem"
        title="Confidently Wrong — Baseline vs. ControlPlane"
        subtitle="A naive AI pipeline ships whatever the model generates, with no warning, whether it's right or not. This is the same response run two ways: what a baseline tool would have delivered untouched, and what ControlPlane actually delivers once the risk engine and policy gate have run."
      />

      <div className="p-8 space-y-6">
        {metrics && metrics.total_responses > 0 && (
          <div className="grid grid-cols-3 gap-4">
            <StatTile
              label="Confidently wrong, caught"
              value={metrics.confidently_wrong_caught}
              accent="#F87171"
              sublabel="responses a naive pipeline would have shipped unchanged"
            />
            <StatTile
              label="Catch rate"
              value={`${metrics.confidently_wrong_rate}%`}
              accent="#FBBF24"
              sublabel="of all traffic across seeded history"
            />
            <StatTile
              label="Delivered safely (Allow)"
              value={metrics.safe}
              accent="#34D399"
              sublabel="genuinely fine, passed straight through"
            />
          </div>
        )}

        <Card>
          <div className="flex flex-col sm:flex-row gap-3 items-start sm:items-end">
            <div className="flex-1">
              <label className="block text-xs text-ink-500 uppercase tracking-widest font-semibold mb-2">Application</label>
              <select
                value={appKey}
                onChange={(e) => setAppKey(e.target.value)}
                className="w-full bg-base-800 border border-base-600 rounded-lg px-3 py-2.5 text-sm focus-ring"
              >
                {apps.map((a) => <option key={a.key} value={a.key}>{a.name}</option>)}
              </select>
            </div>
            <div className="flex-1">
              <label className="block text-xs text-ink-500 uppercase tracking-widest font-semibold mb-2">Scenario</label>
              <select
                value={scenarioKey}
                onChange={(e) => setScenarioKey(e.target.value)}
                className="w-full bg-base-800 border border-base-600 rounded-lg px-3 py-2.5 text-sm focus-ring"
              >
                {scenariosForApp.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}
              </select>
            </div>
            <button
              onClick={run}
              disabled={loading}
              className="px-5 py-2.5 rounded-lg bg-gradient-to-r from-brand-500 to-brand-600 text-white font-semibold text-sm shadow-glow disabled:opacity-50 whitespace-nowrap"
            >
              {loading ? "Running…" : "Run comparison"}
            </button>
          </div>
        </Card>

        {result && (
          <>
            <div className="flex items-center justify-between">
              <div className="text-sm text-ink-300">
                <span className="text-ink-500">User asked:</span> <span className="text-ink-100">“{result.response.user_input}”</span>
              </div>
              {bc.would_have_been_wrong ? (
                <span className="text-xs font-semibold uppercase tracking-widest px-3 py-1.5 rounded-full text-risk-critical bg-risk-critical/10 border border-risk-critical/30">
                  A baseline tool would have gotten this wrong
                </span>
              ) : (
                <span className="text-xs font-semibold uppercase tracking-widest px-3 py-1.5 rounded-full text-risk-safe bg-risk-safe/10 border border-risk-safe/30">
                  Genuinely safe response
                </span>
              )}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card className={bc.would_have_been_wrong ? "border-risk-critical/40" : "border-base-700"}>
                <CardHeader
                  eyebrow="No Governance Layer"
                  title={bc.baseline_label}
                  action={
                    <span className="text-[10.5px] font-semibold uppercase tracking-widest text-risk-critical bg-risk-critical/10 border border-risk-critical/30 rounded px-2 py-1">
                      Delivered unconditionally
                    </span>
                  }
                />
                <p className="text-sm text-ink-100 bg-base-800 rounded-lg p-4 whitespace-pre-wrap leading-relaxed">
                  {bc.baseline_delivered_output}
                </p>
                <p className="text-xs text-ink-500 mt-3 italic">
                  A typical chatbot / copilot integration ships the model's raw output straight to the user —
                  right or wrong, there is no check in between.
                </p>
              </Card>

              <Card className={bc.would_have_been_wrong ? "border-risk-safe/40" : "border-base-700"}>
                <CardHeader
                  eyebrow="Policy-Gated"
                  title={bc.controlplane_label}
                  action={<DecisionBadge action={result.decision.action} />}
                />
                {bc.controlplane_delivered_output ? (
                  <p className="text-sm text-ink-100 bg-risk-safe/10 border border-risk-safe/20 rounded-lg p-4 whitespace-pre-wrap leading-relaxed">
                    {bc.controlplane_delivered_output}
                  </p>
                ) : (
                  <div className="text-sm text-ink-300 bg-base-800 rounded-lg p-4">
                    <span className="text-risk-critical font-semibold">Nothing delivered automatically.</span>{" "}
                    {result.decision.action === "BLOCK"
                      ? "This response never reaches the user — it's blocked outright by policy."
                      : "This response is held in the Review Queue until a qualified human signs off."}
                  </div>
                )}
                <p className="text-xs text-ink-400 mt-3">{result.decision.reason}</p>
                {bc.risk_category_flagged && (
                  <p className="text-[11px] text-ink-500 mt-2 uppercase tracking-widest font-semibold">
                    Flagged category: {bc.risk_category_flagged}
                  </p>
                )}
              </Card>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
