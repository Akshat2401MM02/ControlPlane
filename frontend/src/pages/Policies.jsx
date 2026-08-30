import { useEffect, useState } from "react";
import Card, { CardHeader } from "../components/Card.jsx";
import { PageHeader } from "../components/Page.jsx";
import { api } from "../services/api.js";

export default function Policies() {
  const [apps, setApps] = useState([]);
  const [policies, setPolicies] = useState([]);
  const [drafts, setDrafts] = useState({});
  const [savingId, setSavingId] = useState(null);
  const [savedId, setSavedId] = useState(null);

  function load() {
    Promise.all([api.applications(), api.policies()]).then(([a, p]) => {
      setApps(a);
      setPolicies(p);
      const d = {};
      p.forEach((pol) => { d[pol.id] = { ...pol }; });
      setDrafts(d);
    });
  }

  useEffect(load, []);

  function appName(id) {
    return apps.find((a) => a.id === id)?.name || "Application";
  }

  function updateDraft(id, field, value) {
    setDrafts({ ...drafts, [id]: { ...drafts[id], [field]: value } });
  }

  function toggleDetector(id, key) {
    const current = drafts[id].detectors_enabled;
    updateDraft(id, "detectors_enabled", { ...current, [key]: !current[key] });
  }

  async function save(id) {
    setSavingId(id);
    setSavedId(null);
    try {
      const d = drafts[id];
      const updated = await api.updatePolicy(id, {
        weight_performance: Number(d.weight_performance),
        weight_cost: Number(d.weight_cost),
        weight_responsibility: Number(d.weight_responsibility),
        threshold_allow: Number(d.threshold_allow),
        threshold_edit: Number(d.threshold_edit),
        threshold_human: Number(d.threshold_human),
        block_on_pii: d.block_on_pii,
        human_review_on_high_impact_uncertainty: d.human_review_on_high_impact_uncertainty,
        latency_budget_ms: Number(d.latency_budget_ms),
        cost_budget_usd: Number(d.cost_budget_usd),
        detectors_enabled: d.detectors_enabled,
        jurisdiction: d.jurisdiction,
      });
      setPolicies((prev) => prev.map((p) => (p.id === id ? updated : p)));
      setDrafts((prev) => ({ ...prev, [id]: updated }));
      setSavedId(id);
      setTimeout(() => setSavedId(null), 2500);
    } catch (e) {
      alert(e.message);
    } finally {
      setSavingId(null);
    }
  }

  return (
    <div>
      <PageHeader
        eyebrow="Governance"
        title="Policy Management"
        subtitle="Configure risk weights, decision thresholds, mandatory rules, and detectors per AI application. Saving bumps the policy version so every change is auditable."
      />

      <div className="p-8 space-y-6">
        {policies.map((pol) => {
          const d = drafts[pol.id] || pol;
          const weightSum = (Number(d.weight_performance) + Number(d.weight_cost) + Number(d.weight_responsibility));
          return (
            <Card key={pol.id}>
              <CardHeader
                eyebrow={`Policy ${d.version}`}
                title={appName(pol.application_id)}
                action={
                  <button
                    onClick={() => save(pol.id)}
                    disabled={savingId === pol.id}
                    className="px-4 py-2 rounded-lg bg-gradient-to-r from-brand-500 to-brand-600 text-white text-sm font-semibold shadow-glow disabled:opacity-50"
                  >
                    {savingId === pol.id ? "Saving…" : savedId === pol.id ? "Saved ✓" : "Save changes"}
                  </button>
                }
              />

              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div>
                  <div className="text-xs text-ink-500 uppercase tracking-widest font-semibold mb-3">
                    Risk weights {weightSum.toFixed(2) !== "1.00" && <span className="text-risk-warn">(normalized automatically)</span>}
                  </div>
                  <WeightSlider label="Performance" value={d.weight_performance} onChange={(v) => updateDraft(pol.id, "weight_performance", v)} />
                  <WeightSlider label="Cost" value={d.weight_cost} onChange={(v) => updateDraft(pol.id, "weight_cost", v)} />
                  <WeightSlider label="Responsibility" value={d.weight_responsibility} onChange={(v) => updateDraft(pol.id, "weight_responsibility", v)} />

                  <div className="text-xs text-ink-500 uppercase tracking-widest font-semibold mb-3 mt-6">Budgets</div>
                  <NumberField label="Latency budget (ms)" value={d.latency_budget_ms} onChange={(v) => updateDraft(pol.id, "latency_budget_ms", v)} />
                  <NumberField label="Cost budget (USD)" value={d.cost_budget_usd} step="0.001" onChange={(v) => updateDraft(pol.id, "cost_budget_usd", v)} />
                </div>

                <div>
                  <div className="text-xs text-ink-500 uppercase tracking-widest font-semibold mb-3">Decision thresholds (overall risk)</div>
                  <NumberField label="Allow below" value={d.threshold_allow} onChange={(v) => updateDraft(pol.id, "threshold_allow", v)} />
                  <NumberField label="Edit below" value={d.threshold_edit} onChange={(v) => updateDraft(pol.id, "threshold_edit", v)} />
                  <NumberField label="Human review below" value={d.threshold_human} onChange={(v) => updateDraft(pol.id, "threshold_human", v)} />
                  <p className="text-[11px] text-ink-500 mt-1">Above the human-review threshold → Block.</p>

                  <div className="text-xs text-ink-500 uppercase tracking-widest font-semibold mb-3 mt-6">Mandatory rules</div>
                  <Toggle label="Block on any PII detected" checked={d.block_on_pii} onChange={(v) => updateDraft(pol.id, "block_on_pii", v)} />
                  <Toggle label="Human review on high-impact uncertainty" checked={d.human_review_on_high_impact_uncertainty} onChange={(v) => updateDraft(pol.id, "human_review_on_high_impact_uncertainty", v)} />

                  <div className="text-xs text-ink-500 uppercase tracking-widest font-semibold mb-3 mt-6">Regulatory context</div>
                  <div className="mb-3">
                    <label className="block text-xs text-ink-300 mb-1">Jurisdiction / applicable regulation</label>
                    <input
                      type="text"
                      value={d.jurisdiction || ""}
                      onChange={(e) => updateDraft(pol.id, "jurisdiction", e.target.value)}
                      className="w-full bg-base-800 border border-base-600 rounded-lg px-3 py-2 text-sm focus-ring"
                      placeholder="e.g. India — DPDP Act 2023"
                    />
                    <p className="text-[11px] text-ink-500 mt-1">
                      Illustrative only — regulations vary by geography/industry and evolve, so this stays
                      policy-configurable rather than hardcoded into detector logic.
                    </p>
                  </div>

                  <div className="text-xs text-ink-500 uppercase tracking-widest font-semibold mb-3 mt-6">Detectors</div>
                  <div className="flex flex-wrap gap-2">
                    {Object.entries(d.detectors_enabled || {}).map(([key, enabled]) => (
                      <button
                        key={key}
                        onClick={() => toggleDetector(pol.id, key)}
                        className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                          enabled ? "bg-brand-500/15 border-brand-500/40 text-ink-100" : "border-base-600 text-ink-500"
                        }`}
                      >
                        {key} {enabled ? "✓" : "off"}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
}

function WeightSlider({ label, value, onChange }) {
  return (
    <div className="mb-3">
      <div className="flex justify-between text-xs mb-1">
        <span className="text-ink-300">{label}</span>
        <span className="mono-num text-ink-100">{Number(value).toFixed(2)}</span>
      </div>
      <input type="range" min="0" max="1" step="0.05" value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full accent-brand-500" />
    </div>
  );
}

function NumberField({ label, value, onChange, step = "1" }) {
  return (
    <div className="mb-3">
      <label className="block text-xs text-ink-300 mb-1">{label}</label>
      <input type="number" step={step} value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full bg-base-800 border border-base-600 rounded-lg px-3 py-2 text-sm focus-ring mono-num" />
    </div>
  );
}

function Toggle({ label, checked, onChange }) {
  return (
    <label className="flex items-center justify-between py-1.5 cursor-pointer">
      <span className="text-xs text-ink-300">{label}</span>
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)}
        className="w-4 h-4 accent-brand-500" />
    </label>
  );
}
