import { useEffect, useState } from "react";
import Card from "../components/Card.jsx";
import { PageHeader } from "../components/Page.jsx";
import DecisionBadge from "../components/DecisionBadge.jsx";
import { api } from "../services/api.js";

export default function AuditLogs() {
  const [logs, setLogs] = useState([]);
  const [apps, setApps] = useState([]);
  const [appKey, setAppKey] = useState("");
  const [decision, setDecision] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => { api.applications().then(setApps).catch(() => {}); }, []);

  useEffect(() => {
    setLoading(true);
    const params = {};
    if (appKey) params.application_key = appKey;
    if (decision) params.decision = decision;
    api.auditLogs(params).then(setLogs).finally(() => setLoading(false));
  }, [appKey, decision]);

  return (
    <div>
      <PageHeader
        eyebrow="Compliance"
        title="Audit Logs"
        subtitle="Every ControlPlane decision — automated or human-overridden — generates an immutable audit record."
        action={
          <div className="flex gap-2">
            <select value={appKey} onChange={(e) => setAppKey(e.target.value)}
              className="bg-base-800 border border-base-600 rounded-lg px-3 py-2 text-sm focus-ring">
              <option value="">All applications</option>
              {apps.map((a) => <option key={a.key} value={a.key}>{a.name}</option>)}
            </select>
            <select value={decision} onChange={(e) => setDecision(e.target.value)}
              className="bg-base-800 border border-base-600 rounded-lg px-3 py-2 text-sm focus-ring">
              <option value="">All decisions</option>
              <option value="ALLOW">Allow</option>
              <option value="EDIT">Edit</option>
              <option value="BLOCK">Block</option>
              <option value="HUMAN_REVIEW">Human review</option>
            </select>
          </div>
        }
      />

      <div className="p-8">
        <Card padded={false}>
          {loading ? (
            <p className="text-sm text-ink-500 p-6">Loading…</p>
          ) : logs.length === 0 ? (
            <p className="text-sm text-ink-500 p-6">No audit records match this filter.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-base-700 text-ink-500 text-[10.5px] uppercase tracking-widest">
                    <th className="text-left px-5 py-3">Timestamp</th>
                    <th className="text-left px-5 py-3">Application</th>
                    <th className="text-left px-5 py-3">Model</th>
                    <th className="text-left px-5 py-3">Overall</th>
                    <th className="text-left px-5 py-3">Decision</th>
                    <th className="text-left px-5 py-3">Policy</th>
                    <th className="text-left px-5 py-3">Override</th>
                    <th className="text-left px-5 py-3">Reason</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-base-700">
                  {logs.map((log) => (
                    <tr key={log.id} className="hover:bg-base-800/60">
                      <td className="px-5 py-3 text-ink-400 text-xs whitespace-nowrap">{new Date(log.created_at).toLocaleString()}</td>
                      <td className="px-5 py-3 text-ink-100 text-xs">{log.application_key}</td>
                      <td className="px-5 py-3 text-ink-400 text-xs">{log.model_name}</td>
                      <td className="px-5 py-3 mono-num text-ink-100 text-xs">{log.overall_score}</td>
                      <td className="px-5 py-3"><DecisionBadge action={log.decision} /></td>
                      <td className="px-5 py-3 text-ink-400 text-xs">{log.policy_version}</td>
                      <td className="px-5 py-3 text-xs">
                        {log.human_override ? <span className="text-brand-400">Human</span> : <span className="text-ink-600">—</span>}
                      </td>
                      <td className="px-5 py-3 text-ink-400 text-xs max-w-md truncate" title={log.reason}>{log.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
