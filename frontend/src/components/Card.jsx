export default function Card({ children, className = "", padded = true }) {
  return (
    <div
      className={`bg-base-900 border border-base-700 rounded-xl ${padded ? "p-5" : ""} ${className}`}
    >
      {children}
    </div>
  );
}

export function CardHeader({ title, eyebrow, action }) {
  return (
    <div className="flex items-start justify-between mb-4">
      <div>
        {eyebrow && (
          <div className="text-brand-400 text-[10.5px] font-semibold uppercase tracking-widest mb-1">
            {eyebrow}
          </div>
        )}
        <h3 className="font-display text-base font-semibold text-ink-100">{title}</h3>
      </div>
      {action}
    </div>
  );
}
