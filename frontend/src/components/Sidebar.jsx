import { NavLink } from "react-router-dom";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: "◆" },
  { to: "/compare", label: "Confidently Wrong?", icon: "⚖" },
  { to: "/checker", label: "Live Checker", icon: "▣" },
  { to: "/responses", label: "Responses", icon: "☰" },
  { to: "/reviews", label: "Review Queue", icon: "◐" },
  { to: "/policies", label: "Policies", icon: "⚙" },
  { to: "/knowledge", label: "Knowledge Base", icon: "▤" },
  { to: "/audit", label: "Audit Logs", icon: "▦" },
  { to: "/feedback", label: "Learning Loop", icon: "↻" },
];

export default function Sidebar({ demoMode }) {
  return (
    <aside className="w-64 shrink-0 border-r border-base-700 bg-base-900/60 backdrop-blur flex flex-col h-screen sticky top-0">
      <div className="px-5 py-6 border-b border-base-700">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-brand-400 to-brand-600 flex items-center justify-center shadow-glow">
            <span className="text-white font-display font-bold text-sm">C</span>
          </div>
          <div>
            <div className="font-display font-semibold text-ink-100 leading-tight">ControlPlane<span className="text-brand-400">.ai</span></div>
            <div className="text-[10px] text-ink-500 uppercase tracking-widest">Risk Control Layer</div>
          </div>
        </div>
        <div className="mt-3">
          <span
            className={`text-[10px] font-semibold uppercase tracking-widest px-2 py-1 rounded border ${
              demoMode
                ? "text-brand-400 border-brand-500/40 bg-brand-500/10"
                : "text-risk-safe border-risk-safe/40 bg-risk-safe/10"
            }`}
          >
            {demoMode === null ? "..." : demoMode ? "Demo Mode" : "Live Model Mode"}
          </span>
        </div>
      </div>

      <nav className="flex-1 py-4 px-3 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === "/"}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors focus-ring ${
                isActive
                  ? "bg-brand-500/15 text-ink-100 border border-brand-500/30"
                  : "text-ink-300 hover:text-ink-100 hover:bg-base-800 border border-transparent"
              }`
            }
          >
            <span className="text-brand-400 w-4 text-center text-xs">{item.icon}</span>
            {item.label}
          </NavLink>
        ))}
      </nav>

      <div className="px-5 py-4 border-t border-base-700 text-[11px] text-ink-500 leading-relaxed">
        Model-agnostic control layer for AI applications.
        <br />Accenture Innovation Challenge 2026 — Round 2 Prototype.
      </div>
    </aside>
  );
}
