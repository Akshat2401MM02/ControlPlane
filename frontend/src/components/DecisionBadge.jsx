const DECISION_STYLE = {
  ALLOW: { color: "#34D399", label: "Allow" },
  EDIT: { color: "#FBBF24", label: "Edit" },
  BLOCK: { color: "#F87171", label: "Block" },
  HUMAN_REVIEW: { color: "#9B87F5", label: "Human review" },
};

export default function DecisionBadge({ action, size = "md" }) {
  const style = DECISION_STYLE[action] || { color: "#8B93A7", label: action };
  const pad = size === "lg" ? "px-3 py-1.5 text-sm" : "px-2.5 py-1 text-xs";
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md font-semibold uppercase tracking-wide ${pad}`}
      style={{ color: style.color, backgroundColor: `${style.color}1A`, border: `1px solid ${style.color}45` }}
    >
      <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: style.color }} />
      {style.label}
    </span>
  );
}
