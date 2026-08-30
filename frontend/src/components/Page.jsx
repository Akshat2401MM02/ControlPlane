export function PageHeader({ eyebrow, title, subtitle, action }) {
  return (
    <div className="flex items-start justify-between px-8 pt-8 pb-6 border-b border-base-700">
      <div>
        {eyebrow && (
          <div className="text-brand-400 text-xs font-semibold uppercase tracking-widest mb-2">{eyebrow}</div>
        )}
        <h1 className="font-display text-2xl font-semibold text-ink-100">{title}</h1>
        {subtitle && <p className="text-ink-300 text-sm mt-1.5 max-w-2xl">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

export function StatTile({ label, value, sublabel, accent }) {
  return (
    <div className="bg-base-900 border border-base-700 rounded-xl p-4">
      <div className="text-ink-500 text-[10.5px] font-semibold uppercase tracking-widest mb-2">{label}</div>
      <div className="mono-num text-2xl font-semibold" style={{ color: accent || "#EEF1F7" }}>
        {value}
      </div>
      {sublabel && <div className="text-ink-500 text-xs mt-1">{sublabel}</div>}
    </div>
  );
}
