const bandColor = (score) => {
  if (score <= 30) return { color: "#34D399", label: "low" };
  if (score <= 60) return { color: "#FBBF24", label: "medium" };
  if (score <= 80) return { color: "#FB923C", label: "high" };
  return { color: "#F87171", label: "critical" };
};

export default function RiskMeter({ label, score, segments = 10, size = "md" }) {
  const { color, label: band } = bandColor(score);
  const filled = Math.round((score / 100) * segments);
  const textSize = size === "lg" ? "text-sm" : "text-xs";

  return (
    <div className="w-full">
      <div className={`flex items-center justify-between ${textSize} mb-1.5`}>
        <span className="text-ink-300 font-medium tracking-wide uppercase" style={{ fontSize: "10.5px", letterSpacing: "0.08em" }}>
          {label}
        </span>
        <span className="mono-num font-semibold" style={{ color }}>
          {Math.round(score)}
          <span className="text-ink-500 font-normal"> /100</span>
        </span>
      </div>
      <div className="risk-meter" style={{ color }} role="meter" aria-valuenow={score} aria-valuemin={0} aria-valuemax={100} aria-label={`${label}: ${band}`}>
        {Array.from({ length: segments }).map((_, i) => (
          <div
            key={i}
            className={`seg ${i < filled ? "on" : ""}`}
            style={i < filled ? { backgroundColor: color } : undefined}
          />
        ))}
      </div>
    </div>
  );
}

export function RiskBandLabel({ score }) {
  const { color, label } = bandColor(score);
  return (
    <span
      className="px-2 py-0.5 rounded text-xs font-semibold uppercase tracking-wide"
      style={{ color, backgroundColor: `${color}1A`, border: `1px solid ${color}40` }}
    >
      {label}
    </span>
  );
}
