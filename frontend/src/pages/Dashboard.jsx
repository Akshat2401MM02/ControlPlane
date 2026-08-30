import { useEffect, useState } from "react";
import {
  ResponsiveContainer, PieChart, Pie, Cell, Tooltip, Legend,
  LineChart, Line, XAxis, YAxis, CartesianGrid, BarChart, Bar,
} from "recharts";
import { PageHeader, StatTile } from "../components/Page.jsx";
import Card, { CardHeader } from "../components/Card.jsx";
import { api } from "../services/api.js";

const DECISION_COLORS = { ALLOW: "#34D399", EDIT: "#FBBF24", BLOCK: "#F87171", HUMAN_REVIEW: "#9B87F5" };

export default function Dashboard() {
  const [metrics, setMetrics] = useState(null);
  const [series, setSeries] = useState([]);
  const [appKey, setAppKey] = useState("");
  const [apps, setApps] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.applications().then(setApps).catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      api.dashboard(appKey ? { application_key: appKey } : {}),
      api.metrics(),
    ])
      .then(([m, s]) => {
        setMetrics(m);
        setSeries(appKey ? s.filter((x) => x.application_key === appKey) : s);
      })
      .finally(() => setLoading(false));
  }, [appKey]);

  if (loading && !metrics) {
    return <div className="p-8 text-ink-300">Loading dashboard…</div>;
  }
  if (!metrics) return null;

  const decisionData = [
    { name: "Allow", value: metrics.safe, color: DECISION_COLORS.ALLOW },
    { name: "Edit", value: metrics.edited, color: DECISION_COLORS.EDIT },
    { name: "Block", value: metrics.blocked, color: DECISION_COLORS.BLOCK },
    { name: "Human review", value: metrics.human_review, color: DECISION_COLORS.HUMAN_REVIEW },
  ];

  const riskOverTime = series.map((s, i) => ({
    idx: i + 1,
    overall: s.overall_risk,
    performance: s.performance_risk,
    responsibility: s.responsibility_risk,
  }));

  const costOverTime = series.map((s, i) => ({
    idx: i + 1,
    withCP: s.estimated_cost_usd,
    withoutCP: s.estimated_cost_without_controlplane_usd,
  }));

  const pathData = [
    { name: "Fast Path", value: metrics.fast_path_pct },
    { name: "Deep Evaluation", value: metrics.deep_eval_pct },
  ];

  return (
    <div>
      <PageHeader
        eyebrow="Enterprise Overview"
        title="Dashboard"
        subtitle="Live signal from every response that has passed through the ControlPlane checker across all connected AI applications."
        action={
          <select
            value={appKey}
            onChange={(e) => setAppKey(e.target.value)}
            className="bg-base-800 border border-base-600 rounded-lg px-3 py-2 text-sm text-ink-100 focus-ring"
          >
            <option value="">All applications</option>
            {apps.map((a) => (
              <option key={a.key} value={a.key}>{a.name}</option>
            ))}
          </select>
        }
      />

      <div className="p-8 space-y-6">
        {metrics.total_responses === 0 ? (
          <Card>
            <p className="text-ink-300 text-sm">
              No responses recorded yet. Head to <span className="text-brand-400">Live Checker</span> to run a
              demo scenario, or run <code className="text-xs bg-base-800 px-1.5 py-0.5 rounded">python -m app.database.seed</code> in
              the backend to populate historical demo data.
            </p>
          </Card>
        ) : (
          <>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <StatTile label="Total responses" value={metrics.total_responses} />
              <StatTile label="Safe (Allow)" value={metrics.safe} accent="#34D399" />
              <StatTile label="Edited" value={metrics.edited} accent="#FBBF24" />
              <StatTile label="Blocked" value={metrics.blocked} accent="#F87171" />
              <StatTile label="Human review" value={metrics.human_review} accent="#9B87F5" />
              <StatTile label="Average risk" value={metrics.average_risk} sublabel="/ 100" />
              <StatTile label="Avg. latency" value={`${metrics.average_latency_ms}`} sublabel="ms per check" />
              <StatTile label="Est. cost (with ControlPlane)" value={`$${metrics.estimated_cost_total_usd}`} />
            </div>

            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <StatTile label="Confidently wrong, caught" value={metrics.confidently_wrong_caught} accent="#F87171"
                sublabel="a baseline tool would have shipped these unchanged" />
              <StatTile label="Cost saved via fast-path" value={`$${metrics.estimated_cost_saved_usd}`} accent="#34D399"
                sublabel="vs. deep-eval-everything baseline" />
              <StatTile label="Fast path" value={`${metrics.fast_path_pct}%`} accent="#34D399" sublabel="handled without deep evaluation" />
              <StatTile label="Deep evaluation" value={`${metrics.deep_eval_pct}%`} accent="#9B87F5" sublabel="escalated for full grounding+bias check" />
              <StatTile label="Human reviews avoided" value={metrics.human_reviews_avoided} sublabel="via fast-path confidence" />
              <StatTile label="False positive rate" value={`${(metrics.false_positive_rate * 100).toFixed(1)}%`} accent="#FBBF24" />
              <StatTile label="False negative rate" value={`${(metrics.false_negative_rate * 100).toFixed(1)}%`} accent="#F87171" />
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <Card>
                <CardHeader eyebrow="Policy Gate" title="Decision distribution" />
                <ResponsiveContainer width="100%" height={220}>
                  <PieChart>
                    <Pie data={decisionData} dataKey="value" nameKey="name" innerRadius={50} outerRadius={80} paddingAngle={3}>
                      {decisionData.map((d, i) => <Cell key={i} fill={d.color} />)}
                    </Pie>
                    <Tooltip contentStyle={tooltipStyle} />
                    <Legend wrapperStyle={{ fontSize: 12, color: "#B7C0D1" }} />
                  </PieChart>
                </ResponsiveContainer>
              </Card>

              <Card>
                <CardHeader eyebrow="Adaptive Architecture" title="Fast path vs. deep evaluation" />
                <ResponsiveContainer width="100%" height={220}>
                  <PieChart>
                    <Pie data={pathData} dataKey="value" nameKey="name" innerRadius={50} outerRadius={80} paddingAngle={3}>
                      <Cell fill="#34D399" />
                      <Cell fill="#9B87F5" />
                    </Pie>
                    <Tooltip contentStyle={tooltipStyle} formatter={(v) => `${v}%`} />
                    <Legend wrapperStyle={{ fontSize: 12, color: "#B7C0D1" }} />
                  </PieChart>
                </ResponsiveContainer>
              </Card>

              <Card>
                <CardHeader eyebrow="Risk Engine" title="Performance vs. responsibility risk" />
                <ResponsiveContainer width="100%" height={220}>
                  <BarChart data={riskOverTime.slice(-12)}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1C2434" />
                    <XAxis dataKey="idx" tick={{ fontSize: 10, fill: "#8B93A7" }} />
                    <YAxis tick={{ fontSize: 10, fill: "#8B93A7" }} />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Bar dataKey="performance" fill="#FB923C" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="responsibility" fill="#7C5CFC" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </Card>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card>
                <CardHeader eyebrow="Trend" title="Overall risk over time" />
                <ResponsiveContainer width="100%" height={240}>
                  <LineChart data={riskOverTime}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1C2434" />
                    <XAxis dataKey="idx" tick={{ fontSize: 10, fill: "#8B93A7" }} />
                    <YAxis tick={{ fontSize: 10, fill: "#8B93A7" }} domain={[0, 100]} />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Line type="monotone" dataKey="overall" stroke="#7C5CFC" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </Card>

              <Card>
                <CardHeader eyebrow="Business Value" title="Cost with vs. without ControlPlane" />
                <ResponsiveContainer width="100%" height={240}>
                  <LineChart data={costOverTime}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1C2434" />
                    <XAxis dataKey="idx" tick={{ fontSize: 10, fill: "#8B93A7" }} />
                    <YAxis tick={{ fontSize: 10, fill: "#8B93A7" }} />
                    <Tooltip contentStyle={tooltipStyle} formatter={(v) => `$${Number(v).toFixed(5)}`} />
                    <Legend wrapperStyle={{ fontSize: 12, color: "#B7C0D1" }} />
                    <Line type="monotone" dataKey="withCP" name="With ControlPlane" stroke="#FB923C" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="withoutCP" name="Without ControlPlane" stroke="#34D399" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </Card>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

const tooltipStyle = {
  backgroundColor: "#141A26",
  border: "1px solid #2A3345",
  borderRadius: 8,
  fontSize: 12,
  color: "#EEF1F7",
};
